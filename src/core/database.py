"""Async persistence engine for the Whisker headless core backend.

The database comes from ``WHISKER_DATABASE_URL`` (see ``src/db/engine.py``). Without it,
``db_path`` selects a SQLite file. Schema is created by ``alembic upgrade head`` at open.
"""

from __future__ import annotations

import asyncio
import functools
import inspect
import json
import logging
import sqlite3
import uuid
from collections.abc import Callable, Coroutine
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path
from types import TracebackType
from typing import Any, Self, TypeVar

from sqlalchemy import event
from sqlalchemy.exc import DBAPIError, OperationalError
from sqlalchemy.ext.asyncio import AsyncEngine
from sqlalchemy.pool import NullPool

from ..db.engine import (
    async_transaction as _base_async_transaction,
)
from ..db.engine import (
    build_async_engine,
    ensure_schema,
    is_sqlite,
    resolve_url,
)
from .models import (
    BubbledOption,
    BubbledQuery,
    ChatMessage,
    ChatSession,
    ClientReviewCard,
    KanbanCard,
    MemoryProposal,
    OfficeTeam,
    SupervisorTask,
    TaskNode,
    VerificationReport,
)
from .tasks import ExponentialBackoffRetry, MaxRetriesExceededError

logger = logging.getLogger(__name__)

T = TypeVar("T")


def _is_db_locked_error(exc: BaseException) -> bool:
    msg = str(exc).lower()
    return "database is locked" in msg or "database table is locked" in msg or "busy" in msg


class DatabaseLockRetry(ExponentialBackoffRetry):
    """Exponential backoff retry handler for SQLite database lock errors."""

    def __init__(
        self,
        max_retries: int = 5,
        base_delay: float = 0.05,
        max_delay: float = 2.0,
        backoff_factor: float = 2.0,
    ) -> None:
        super().__init__(
            max_retries=max_retries,
            base_delay=base_delay,
            max_delay=max_delay,
            backoff_factor=backoff_factor,
            retryable_exceptions=(OperationalError, sqlite3.OperationalError, DBAPIError),
        )

    async def execute_async(
        self,
        fn: Callable[..., Coroutine[Any, Any, T]],
        *args: Any,
        **kwargs: Any,
    ) -> T:
        last_exc: BaseException | None = None
        for attempt in range(self.max_retries + 1):
            try:
                return await fn(*args, **kwargs)
            except (OperationalError, sqlite3.OperationalError, DBAPIError) as exc:
                if not _is_db_locked_error(exc):
                    raise
                last_exc = exc
                if attempt == self.max_retries:
                    break
                delay = self.compute_delay(attempt)
                logger.warning(
                    "Database lock detected on attempt %d/%d: %s. Retrying in %.3fs",
                    attempt + 1,
                    self.max_retries,
                    exc,
                    delay,
                )
                await asyncio.sleep(delay)

        raise MaxRetriesExceededError(
            f"Database operation failed after {self.max_retries} retries due to lock: {last_exc}",
            last_exception=last_exc,
        ) from last_exc


@asynccontextmanager
async def async_transaction(engine: AsyncEngine) -> Any:
    handler = DatabaseLockRetry(max_retries=5, base_delay=0.05, max_delay=2.0)
    async with _base_async_transaction(engine) as tx:
        orig_execute = tx.execute
        orig_executemany = tx.executemany

        async def _execute_with_retry(*args: Any, **kwargs: Any) -> Any:
            return await handler.execute_async(orig_execute, *args, **kwargs)

        async def _executemany_with_retry(*args: Any, **kwargs: Any) -> Any:
            return await handler.execute_async(orig_executemany, *args, **kwargs)

        tx.execute = _execute_with_retry  # type: ignore[method-assign]
        tx.executemany = _executemany_with_retry  # type: ignore[method-assign]
        yield tx


def _configure_sqlite_wal(dbapi_connection: Any, _record: Any) -> None:
    """Connection hook to ensure SQLite connections execute PRAGMA journal_mode = WAL and PRAGMA busy_timeout = 5000."""
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA journal_mode = WAL")
    cursor.execute("PRAGMA busy_timeout = 5000")
    cursor.close()


def with_db_lock_retry[R](fn: Callable[..., Coroutine[Any, Any, R]]) -> Callable[..., Coroutine[Any, Any, R]]:
    @functools.wraps(fn)
    async def wrapper(self: Any, *args: Any, **kwargs: Any) -> R:
        handler: DatabaseLockRetry = getattr(self, "retry_handler", None) or DatabaseLockRetry()
        return await handler.execute_async(fn, self, *args, **kwargs)

    return wrapper


def _apply_db_lock_retries[C: type](cls: C) -> C:
    for attr_name, attr_val in list(cls.__dict__.items()):
        if inspect.iscoroutinefunction(attr_val) and not attr_name.startswith("__") and attr_name not in ("close",):
            setattr(cls, attr_name, with_db_lock_retry(attr_val))
    return cls


@_apply_db_lock_retries
class Database:
    """Async database manager for chat, tasks, bubbled queries, and memory proposals."""

    def __init__(
        self,
        db_path: str | Path = "whisker.db",
        *,
        pool_recycle: int = 3600,
        pool_pre_ping: bool = True,
    ) -> None:
        if str(db_path) == ":memory:":
            raise ValueError(
                "Database needs a file path; ':memory:' is not shared across pooled connections"
            )
        self.db_path = str(db_path)
        if not self.db_path.startswith("file:"):
            Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        url = resolve_url(self.db_path)
        ensure_schema(url)
        self.url = url
        self.retry_handler = DatabaseLockRetry(max_retries=5, base_delay=0.05, max_delay=2.0)

        if self.url.startswith("sqlite") or is_sqlite(self.url):
            self._engine: AsyncEngine = build_async_engine(url)
            # Ensure SQLite NullPool is strictly preserved when database URL starts with sqlite
            if not isinstance(self._engine.sync_engine.pool, NullPool):
                raise RuntimeError("SQLite engine must use NullPool")
            event.listen(self._engine.sync_engine, "connect", _configure_sqlite_wal)
        else:
            self._engine: AsyncEngine = build_async_engine(
                url,
                pool_recycle=pool_recycle,
                pool_pre_ping=pool_pre_ping,
            )

    @property
    def engine(self) -> AsyncEngine:
        """Async engine for this database."""
        return self._engine

    async def close(self) -> None:
        """Dispose the connection pool."""
        await self._engine.dispose()

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        await self.close()

    # --- Chat Sessions CRUD ---

    async def create_session(self, session: ChatSession) -> ChatSession:
        async with async_transaction(self._engine) as tx:
            await tx.execute(
                """
                INSERT INTO chat_sessions (session_id, title, created_at, updated_at, model, metadata)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    session.session_id,
                    session.title,
                    session.created_at.isoformat(),
                    session.updated_at.isoformat(),
                    session.model,
                    json.dumps(session.metadata),
                ),
            )
        return session

    async def get_session(self, session_id: str) -> ChatSession | None:
        async with async_transaction(self._engine) as tx:
            cursor = await tx.execute(
                "SELECT session_id, title, created_at, updated_at, model, metadata FROM chat_sessions WHERE session_id = ?",
                (session_id,),
            )
            row = cursor.fetchone()
        if row is None:
            return None
        return ChatSession(
            session_id=row["session_id"],
            title=row["title"],
            created_at=datetime.fromisoformat(row["created_at"]),
            updated_at=datetime.fromisoformat(row["updated_at"]),
            model=row["model"],
            metadata=json.loads(row["metadata"]),
        )

    async def list_sessions(self) -> list[ChatSession]:
        async with async_transaction(self._engine) as tx:
            cursor = await tx.execute(
                "SELECT session_id, title, created_at, updated_at, model, metadata FROM chat_sessions ORDER BY updated_at DESC"
            )
            rows = cursor.fetchall()
        return [
            ChatSession(
                session_id=r["session_id"],
                title=r["title"],
                created_at=datetime.fromisoformat(r["created_at"]),
                updated_at=datetime.fromisoformat(r["updated_at"]),
                model=r["model"],
                metadata=json.loads(r["metadata"]),
            )
            for r in rows
        ]

    async def delete_session(self, session_id: str) -> bool:
        async with async_transaction(self._engine) as tx:
            cursor = await tx.execute(
                "DELETE FROM chat_sessions WHERE session_id = ?",
                (session_id,),
            )
            return cursor.rowcount > 0

    # --- Chat Messages CRUD ---

    async def append_message(self, message: ChatMessage) -> ChatMessage:
        async with async_transaction(self._engine) as tx:
            await tx.execute(
                """
                INSERT INTO chat_messages (message_id, session_id, role, content, created_at, tokens, redacted)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    message.message_id,
                    message.session_id,
                    message.role,
                    message.content,
                    message.created_at.isoformat(),
                    message.tokens,
                    1 if message.redacted else 0,
                ),
            )
            await tx.execute(
                "UPDATE chat_sessions SET updated_at = ? WHERE session_id = ?",
                (datetime.now(UTC).isoformat(), message.session_id),
            )
        return message

    async def list_messages(self, session_id: str) -> list[ChatMessage]:
        async with async_transaction(self._engine) as tx:
            cursor = await tx.execute(
                "SELECT message_id, session_id, role, content, created_at, tokens, redacted FROM chat_messages WHERE session_id = ? ORDER BY created_at ASC",
                (session_id,),
            )
            rows = cursor.fetchall()
        return [
            ChatMessage(
                message_id=r["message_id"],
                session_id=r["session_id"],
                role=r["role"],
                content=r["content"],
                created_at=datetime.fromisoformat(r["created_at"]),
                tokens=r["tokens"],
                redacted=bool(r["redacted"]),
            )
            for r in rows
        ]

    # --- Kanban Cards & Tasks CRUD ---

    async def create_card(self, card: KanbanCard) -> KanbanCard:
        async with async_transaction(self._engine) as tx:
            await tx.execute(
                """
                INSERT INTO kanban_cards (card_id, title, description, status, priority, assigned_tier, category, is_pinned, created_at, updated_at, dependencies)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    card.card_id,
                    card.title,
                    card.description,
                    card.status,
                    card.priority,
                    card.assigned_tier,
                    card.category,
                    int(card.is_pinned),
                    card.created_at.isoformat(),
                    card.updated_at.isoformat(),
                    json.dumps(card.dependencies),
                ),
            )
        return card

    async def get_card(self, card_id: str) -> KanbanCard | None:
        async with async_transaction(self._engine) as tx:
            cursor = await tx.execute(
                "SELECT card_id, title, description, status, priority, assigned_tier, category, is_pinned, created_at, updated_at, dependencies FROM kanban_cards WHERE card_id = ?",
                (card_id,),
            )
            row = cursor.fetchone()
        if row is None:
            return None
        return KanbanCard(
            card_id=row["card_id"],
            title=row["title"],
            description=row["description"],
            status=row["status"],
            priority=row["priority"],
            assigned_tier=row["assigned_tier"],
            category=row["category"],
            is_pinned=bool(row["is_pinned"]),
            created_at=datetime.fromisoformat(row["created_at"]),
            updated_at=datetime.fromisoformat(row["updated_at"]),
            dependencies=json.loads(row["dependencies"]),
        )

    async def list_cards(self, status: str | None = None) -> list[KanbanCard]:
        async with async_transaction(self._engine) as tx:
            if status is not None and status != "all":
                cursor = await tx.execute(
                    "SELECT card_id, title, description, status, priority, assigned_tier, category, is_pinned, created_at, updated_at, dependencies FROM kanban_cards WHERE status = ? ORDER BY created_at ASC",
                    (status,),
                )
            else:
                cursor = await tx.execute(
                    "SELECT card_id, title, description, status, priority, assigned_tier, category, is_pinned, created_at, updated_at, dependencies FROM kanban_cards ORDER BY created_at ASC"
                )
            rows = cursor.fetchall()
        return [
            KanbanCard(
                card_id=r["card_id"],
                title=r["title"],
                description=r["description"],
                status=r["status"],
                priority=r["priority"],
                assigned_tier=r["assigned_tier"],
                category=r["category"],
                is_pinned=bool(r["is_pinned"]),
                created_at=datetime.fromisoformat(r["created_at"]),
                updated_at=datetime.fromisoformat(r["updated_at"]),
                dependencies=json.loads(r["dependencies"]),
            )
            for r in rows
        ]

    async def update_card(
        self, card_id: str, updates: dict[str, Any]
    ) -> KanbanCard | None:
        card = await self.get_card(card_id)
        if card is None:
            return None
        now_utc = datetime.now(UTC)
        title = updates.get("title", card.title)
        description = updates.get("description", card.description)
        status = updates.get("status", card.status)
        priority = updates.get("priority", card.priority)
        assigned_tier = updates.get("assigned_tier", card.assigned_tier)
        category = updates.get("category", card.category)
        is_pinned = updates.get("is_pinned", card.is_pinned)
        dependencies = updates.get("dependencies", card.dependencies)

        updated_card = KanbanCard(
            card_id=card.card_id,
            title=title,
            description=description,
            status=status,
            priority=priority,
            assigned_tier=assigned_tier,
            category=category,
            is_pinned=is_pinned,
            created_at=card.created_at,
            updated_at=now_utc,
            dependencies=dependencies,
        )

        async with async_transaction(self._engine) as tx:
            await tx.execute(
                """
                UPDATE kanban_cards
                SET title = ?, description = ?, status = ?, priority = ?, assigned_tier = ?, category = ?, is_pinned = ?, updated_at = ?, dependencies = ?
                WHERE card_id = ?
                """,
                (
                    updated_card.title,
                    updated_card.description,
                    updated_card.status,
                    updated_card.priority,
                    updated_card.assigned_tier,
                    updated_card.category,
                    int(updated_card.is_pinned),
                    updated_card.updated_at.isoformat(),
                    json.dumps(updated_card.dependencies),
                    card_id,
                ),
            )
        return updated_card

    async def update_card_status(self, card_id: str, status: str) -> KanbanCard | None:
        return await self.update_card(card_id, {"status": status})

    async def delete_card(self, card_id: str) -> bool:
        async with async_transaction(self._engine) as tx:
            cursor = await tx.execute(
                "DELETE FROM kanban_cards WHERE card_id = ?", (card_id,)
            )
            return cursor.rowcount > 0

    async def create_task_node(self, node: TaskNode) -> TaskNode:
        async with async_transaction(self._engine) as tx:
            await tx.execute(
                """
                INSERT INTO task_nodes (node_id, card_id, name, status, agent_assigned)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    node.node_id,
                    node.card_id,
                    node.name,
                    node.status,
                    node.agent_assigned,
                ),
            )
        return node

    async def list_task_nodes(self, card_id: str) -> list[TaskNode]:
        async with async_transaction(self._engine) as tx:
            cursor = await tx.execute(
                "SELECT node_id, card_id, name, status, agent_assigned FROM task_nodes WHERE card_id = ?",
                (card_id,),
            )
            rows = cursor.fetchall()
        return [
            TaskNode(
                node_id=r["node_id"],
                card_id=r["card_id"],
                name=r["name"],
                status=r["status"],
                agent_assigned=r["agent_assigned"],
            )
            for r in rows
        ]

    # --- Bubbled Queries CRUD ---

    async def create_bubbled_query(self, query: BubbledQuery) -> BubbledQuery:
        async with async_transaction(self._engine) as tx:
            await tx.execute(
                """
                INSERT INTO bubbled_queries (query_id, root_problem, status, created_at, resolved_at, appeal_thoughts, resolution, options_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    query.query_id,
                    query.root_problem,
                    query.status,
                    query.created_at.isoformat(),
                    query.resolved_at.isoformat() if query.resolved_at else None,
                    json.dumps(query.appeal_thoughts),
                    query.resolution,
                    json.dumps([opt.model_dump() for opt in query.options]),
                ),
            )
        return query

    async def get_bubbled_query(self, query_id: str) -> BubbledQuery | None:
        async with async_transaction(self._engine) as tx:
            cursor = await tx.execute(
                "SELECT query_id, root_problem, status, created_at, resolved_at, appeal_thoughts, resolution, options_json FROM bubbled_queries WHERE query_id = ?",
                (query_id,),
            )
            row = cursor.fetchone()
        if row is None:
            return None
        return BubbledQuery(
            query_id=row["query_id"],
            root_problem=row["root_problem"],
            status=row["status"],
            created_at=datetime.fromisoformat(row["created_at"]),
            resolved_at=(
                datetime.fromisoformat(row["resolved_at"])
                if row["resolved_at"]
                else None
            ),
            appeal_thoughts=json.loads(row["appeal_thoughts"]),
            resolution=row["resolution"],
            options=[BubbledOption(**o) for o in json.loads(row["options_json"])],
        )

    async def list_bubbled_queries(
        self, status: str | None = None
    ) -> list[BubbledQuery]:
        async with async_transaction(self._engine) as tx:
            if status is not None and status != "all":
                cursor = await tx.execute(
                    "SELECT query_id, root_problem, status, created_at, resolved_at, appeal_thoughts, resolution, options_json FROM bubbled_queries WHERE status = ? ORDER BY created_at DESC",
                    (status,),
                )
            else:
                cursor = await tx.execute(
                    "SELECT query_id, root_problem, status, created_at, resolved_at, appeal_thoughts, resolution, options_json FROM bubbled_queries ORDER BY created_at DESC"
                )
            rows = cursor.fetchall()
        return [
            BubbledQuery(
                query_id=r["query_id"],
                root_problem=r["root_problem"],
                status=r["status"],
                created_at=datetime.fromisoformat(r["created_at"]),
                resolved_at=(
                    datetime.fromisoformat(r["resolved_at"])
                    if r["resolved_at"]
                    else None
                ),
                appeal_thoughts=json.loads(r["appeal_thoughts"]),
                resolution=r["resolution"],
                options=[BubbledOption(**o) for o in json.loads(r["options_json"])],
            )
            for r in rows
        ]

    async def append_appeal_thought(
        self, query_id: str, thought: dict[str, Any]
    ) -> BubbledQuery | None:
        query = await self.get_bubbled_query(query_id)
        if query is None:
            return None
        thoughts = list(query.appeal_thoughts)
        thoughts.append(thought)
        async with async_transaction(self._engine) as tx:
            await tx.execute(
                "UPDATE bubbled_queries SET appeal_thoughts = ? WHERE query_id = ?",
                (json.dumps(thoughts), query_id),
            )
        return await self.get_bubbled_query(query_id)

    async def resolve_bubbled_query(
        self, query_id: str, resolution: str, status: str = "resolved"
    ) -> BubbledQuery | None:
        query = await self.get_bubbled_query(query_id)
        if query is None:
            return None
        resolved_at = datetime.now(UTC)
        async with async_transaction(self._engine) as tx:
            await tx.execute(
                "UPDATE bubbled_queries SET resolution = ?, status = ?, resolved_at = ? WHERE query_id = ?",
                (resolution, status, resolved_at.isoformat(), query_id),
            )
        return await self.get_bubbled_query(query_id)

    # --- Memory Proposals CRUD ---

    async def create_memory_proposal(self, proposal: MemoryProposal) -> MemoryProposal:
        async with async_transaction(self._engine) as tx:
            await tx.execute(
                """
                INSERT INTO memory_proposals (proposal_id, source_chunk, proposed_fact, status, created_at, reviewed_at)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    proposal.proposal_id,
                    proposal.source_chunk,
                    proposal.proposed_fact,
                    proposal.status,
                    proposal.created_at.isoformat(),
                    proposal.reviewed_at.isoformat() if proposal.reviewed_at else None,
                ),
            )
        return proposal

    async def get_memory_proposal(self, proposal_id: str) -> MemoryProposal | None:
        async with async_transaction(self._engine) as tx:
            cursor = await tx.execute(
                "SELECT proposal_id, source_chunk, proposed_fact, status, created_at, reviewed_at FROM memory_proposals WHERE proposal_id = ?",
                (proposal_id,),
            )
            row = cursor.fetchone()
        if row is None:
            return None
        return MemoryProposal(
            proposal_id=row["proposal_id"],
            source_chunk=row["source_chunk"],
            proposed_fact=row["proposed_fact"],
            status=row["status"],
            created_at=datetime.fromisoformat(row["created_at"]),
            reviewed_at=(
                datetime.fromisoformat(row["reviewed_at"])
                if row["reviewed_at"]
                else None
            ),
        )

    async def list_memory_proposals(
        self, status: str | None = None
    ) -> list[MemoryProposal]:
        async with async_transaction(self._engine) as tx:
            if status is not None and status != "all":
                cursor = await tx.execute(
                    "SELECT proposal_id, source_chunk, proposed_fact, status, created_at, reviewed_at FROM memory_proposals WHERE status = ? ORDER BY created_at DESC",
                    (status,),
                )
            else:
                cursor = await tx.execute(
                    "SELECT proposal_id, source_chunk, proposed_fact, status, created_at, reviewed_at FROM memory_proposals ORDER BY created_at DESC"
                )
            rows = cursor.fetchall()
        return [
            MemoryProposal(
                proposal_id=r["proposal_id"],
                source_chunk=r["source_chunk"],
                proposed_fact=r["proposed_fact"],
                status=r["status"],
                created_at=datetime.fromisoformat(r["created_at"]),
                reviewed_at=(
                    datetime.fromisoformat(r["reviewed_at"])
                    if r["reviewed_at"]
                    else None
                ),
            )
            for r in rows
        ]

    async def review_memory_proposal(
        self, proposal_id: str, decision: str
    ) -> MemoryProposal | None:
        proposal = await self.get_memory_proposal(proposal_id)
        if proposal is None:
            return None
        normalized = decision.lower().strip()
        if normalized in {"approve", "approved"}:
            new_status = "approved"
        elif normalized in {"reject", "rejected"}:
            new_status = "rejected"
        else:
            raise ValueError(
                f"Invalid decision '{decision}'. Must be 'approve' or 'reject'."
            )

        reviewed_at = datetime.now(UTC)
        async with async_transaction(self._engine) as tx:
            await tx.execute(
                "UPDATE memory_proposals SET status = ?, reviewed_at = ? WHERE proposal_id = ?",
                (new_status, reviewed_at.isoformat(), proposal_id),
            )
        return await self.get_memory_proposal(proposal_id)

    # --- Client Review Card Operations (6-Month Purge Gate) ---

    async def create_client_review_card(
        self, card: ClientReviewCard
    ) -> ClientReviewCard:
        async with async_transaction(self._engine) as tx:
            await tx.execute(
                """
                INSERT INTO client_review_cards (
                    review_id, title, repo_name, first_snapshot_at, last_snapshot_at,
                    snapshot_count, contract_notes, status, created_at, resolved_at, last_action
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    card.review_id,
                    card.title,
                    card.repo_name,
                    card.first_snapshot_at.isoformat(),
                    card.last_snapshot_at.isoformat(),
                    card.snapshot_count,
                    card.contract_notes,
                    card.status,
                    card.created_at.isoformat(),
                    card.resolved_at.isoformat() if card.resolved_at else None,
                    card.last_action,
                ),
            )
        return card

    async def get_client_review_card(self, review_id: str) -> ClientReviewCard | None:
        async with async_transaction(self._engine) as tx:
            cursor = await tx.execute(
                "SELECT * FROM client_review_cards WHERE review_id = ?;", (review_id,)
            )
            row = cursor.fetchone()
        if row is None:
            return None
        return ClientReviewCard(
            review_id=row["review_id"],
            title=row["title"],
            repo_name=row["repo_name"],
            first_snapshot_at=datetime.fromisoformat(row["first_snapshot_at"]),
            last_snapshot_at=datetime.fromisoformat(row["last_snapshot_at"]),
            snapshot_count=row["snapshot_count"],
            contract_notes=row["contract_notes"],
            status=row["status"],
            created_at=datetime.fromisoformat(row["created_at"]),
            resolved_at=(
                datetime.fromisoformat(row["resolved_at"])
                if row["resolved_at"]
                else None
            ),
            last_action=row["last_action"],
        )

    async def list_client_review_cards(
        self, status: str | None = None
    ) -> list[ClientReviewCard]:
        query = "SELECT * FROM client_review_cards"
        params: list[Any] = []
        if status:
            query += " WHERE status = ?"
            params.append(status)
        query += " ORDER BY created_at DESC;"
        async with async_transaction(self._engine) as tx:
            cursor = await tx.execute(query, params)
            rows = cursor.fetchall()
        return [
            ClientReviewCard(
                review_id=row["review_id"],
                title=row["title"],
                repo_name=row["repo_name"],
                first_snapshot_at=datetime.fromisoformat(row["first_snapshot_at"]),
                last_snapshot_at=datetime.fromisoformat(row["last_snapshot_at"]),
                snapshot_count=row["snapshot_count"],
                contract_notes=row["contract_notes"],
                status=row["status"],
                created_at=datetime.fromisoformat(row["created_at"]),
                resolved_at=(
                    datetime.fromisoformat(row["resolved_at"])
                    if row["resolved_at"]
                    else None
                ),
                last_action=row["last_action"],
            )
            for row in rows
        ]

    async def record_client_review_action(
        self,
        review_id: str,
        action: str,
        operator: str,
        notes: str = "",
    ) -> ClientReviewCard | None:
        card = await self.get_client_review_card(review_id)
        if card is None:
            return None

        now_iso = datetime.now(UTC).isoformat()
        audit_id = str(uuid.uuid4())
        new_status = "resolved" if action in {"extend", "purge"} else "open"

        async with async_transaction(self._engine) as tx:
            await tx.execute(
                """
                UPDATE client_review_cards
                SET status = ?, last_action = ?, resolved_at = ?
                WHERE review_id = ?;
                """,
                (
                    new_status,
                    action,
                    now_iso if new_status == "resolved" else None,
                    review_id,
                ),
            )
            await tx.execute(
                """
                INSERT INTO client_review_audit (
                    audit_id, repo_name, action, timestamp, operator, notes
                ) VALUES (?, ?, ?, ?, ?, ?);
                """,
                (audit_id, card.repo_name, action, now_iso, operator, notes),
            )

        return await self.get_client_review_card(review_id)

    # --- Supervisor Tasks CRUD ---

    async def create_supervisor_task(self, task: SupervisorTask) -> SupervisorTask:
        report_json = (
            task.verification_report.model_dump_json()
            if task.verification_report
            else None
        )
        team_str = (
            task.assigned_team.value
            if isinstance(task.assigned_team, OfficeTeam)
            else str(task.assigned_team)
        )
        async with async_transaction(self._engine) as tx:
            await tx.execute(
                """
                INSERT INTO supervisor_tasks (
                    task_id, title, description, status, assigned_team,
                    dependencies, verification_report, created_at, updated_at,
                    last_activity_at, metadata
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    task.task_id,
                    task.title,
                    task.description,
                    task.status,
                    team_str,
                    json.dumps(task.dependencies),
                    report_json,
                    task.created_at.isoformat(),
                    task.updated_at.isoformat(),
                    task.last_activity_at.isoformat(),
                    json.dumps(task.metadata),
                ),
            )
        return task

    async def get_supervisor_task(self, task_id: str) -> SupervisorTask | None:
        async with async_transaction(self._engine) as tx:
            cursor = await tx.execute(
                """
                SELECT task_id, title, description, status, assigned_team,
                       dependencies, verification_report, created_at, updated_at,
                       last_activity_at, metadata
                FROM supervisor_tasks WHERE task_id = ?
                """,
                (task_id,),
            )
            row = cursor.fetchone()
        if row is None:
            return None

        report = None
        if row["verification_report"]:
            report = VerificationReport.model_validate_json(row["verification_report"])

        return SupervisorTask(
            task_id=row["task_id"],
            title=row["title"],
            description=row["description"],
            status=row["status"],
            assigned_team=OfficeTeam(row["assigned_team"]),
            dependencies=json.loads(row["dependencies"]),
            verification_report=report,
            created_at=datetime.fromisoformat(row["created_at"]),
            updated_at=datetime.fromisoformat(row["updated_at"]),
            last_activity_at=datetime.fromisoformat(row["last_activity_at"]),
            metadata=json.loads(row["metadata"]),
        )

    async def list_supervisor_tasks(
        self,
        status: str | None = None,
        team: str | None = None,
    ) -> list[SupervisorTask]:
        query = """
            SELECT task_id, title, description, status, assigned_team,
                   dependencies, verification_report, created_at, updated_at,
                   last_activity_at, metadata
            FROM supervisor_tasks
        """
        clauses: list[str] = []
        params: list[Any] = []
        if status is not None:
            clauses.append("status = ?")
            params.append(status)
        if team is not None:
            clauses.append("assigned_team = ?")
            params.append(team)

        if clauses:
            query += " WHERE " + " AND ".join(clauses)
        query += " ORDER BY created_at DESC"

        async with async_transaction(self._engine) as tx:
            cursor = await tx.execute(query, tuple(params))
            rows = cursor.fetchall()

        tasks: list[SupervisorTask] = []
        for r in rows:
            report = None
            if r["verification_report"]:
                report = VerificationReport.model_validate_json(
                    r["verification_report"]
                )
            tasks.append(
                SupervisorTask(
                    task_id=r["task_id"],
                    title=r["title"],
                    description=r["description"],
                    status=r["status"],
                    assigned_team=OfficeTeam(r["assigned_team"]),
                    dependencies=json.loads(r["dependencies"]),
                    verification_report=report,
                    created_at=datetime.fromisoformat(r["created_at"]),
                    updated_at=datetime.fromisoformat(r["updated_at"]),
                    last_activity_at=datetime.fromisoformat(r["last_activity_at"]),
                    metadata=json.loads(r["metadata"]),
                )
            )
        return tasks

    async def update_supervisor_task(
        self, task: SupervisorTask
    ) -> SupervisorTask | None:
        report_json = (
            task.verification_report.model_dump_json()
            if task.verification_report
            else None
        )
        team_str = (
            task.assigned_team.value
            if isinstance(task.assigned_team, OfficeTeam)
            else str(task.assigned_team)
        )
        now_iso = datetime.now(UTC).isoformat()
        async with async_transaction(self._engine) as tx:
            await tx.execute(
                """
                UPDATE supervisor_tasks
                SET title = ?, description = ?, status = ?, assigned_team = ?,
                    dependencies = ?, verification_report = ?, updated_at = ?,
                    last_activity_at = ?, metadata = ?
                WHERE task_id = ?
                """,
                (
                    task.title,
                    task.description,
                    task.status,
                    team_str,
                    json.dumps(task.dependencies),
                    report_json,
                    now_iso,
                    task.last_activity_at.isoformat(),
                    json.dumps(task.metadata),
                    task.task_id,
                ),
            )
        return await self.get_supervisor_task(task.task_id)

    async def delete_supervisor_task(self, task_id: str) -> bool:
        async with async_transaction(self._engine) as tx:
            cursor = await tx.execute(
                "DELETE FROM supervisor_tasks WHERE task_id = ?",
                (task_id,),
            )
            return cursor.rowcount > 0

    async def is_sqlite_wal_mode(self) -> bool:
        """Return True if connected to SQLite operating in Write-Ahead Logging (WAL) mode."""
        if not is_sqlite(self.url):
            return False
        async with async_transaction(self._engine) as tx:
            cursor = await tx.execute("PRAGMA journal_mode")
            row = cursor.fetchone()
            if row is None:
                return False
            val = next(iter(row.values())) if hasattr(row, "values") else row[0]
            return str(val).lower() == "wal"
