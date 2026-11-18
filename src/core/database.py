"""Async persistence engine for the Whisker headless core backend.

The database comes from ``WHISKER_DATABASE_URL`` (see ``src/db/engine.py``). Without it,
``db_path`` selects a SQLite file. Schema is created by ``alembic upgrade head`` at open.
"""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime
from pathlib import Path
from types import TracebackType
from typing import Any, Self

from sqlalchemy.ext.asyncio import AsyncEngine

from ..db.engine import (
    async_transaction,
    build_async_engine,
    ensure_schema,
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
    TaskNode,
)


class Database:
    """Async database manager for chat, tasks, bubbled queries, and memory proposals."""

    def __init__(self, db_path: str | Path = "whisker.db") -> None:
        if str(db_path) == ":memory:":
            raise ValueError("Database needs a file path; ':memory:' is not shared across pooled connections")
        self.db_path = str(db_path)
        if not self.db_path.startswith("file:"):
            Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        url = resolve_url(self.db_path)
        ensure_schema(url)
        self.url = url
        self._engine: AsyncEngine = build_async_engine(url)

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

    async def update_card(self, card_id: str, updates: dict[str, Any]) -> KanbanCard | None:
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
            resolved_at=datetime.fromisoformat(row["resolved_at"])
            if row["resolved_at"]
            else None,
            appeal_thoughts=json.loads(row["appeal_thoughts"]),
            resolution=row["resolution"],
            options=[BubbledOption(**o) for o in json.loads(row["options_json"])],
        )

    async def list_bubbled_queries(self, status: str | None = None) -> list[BubbledQuery]:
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
                resolved_at=datetime.fromisoformat(r["resolved_at"])
                if r["resolved_at"]
                else None,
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
            reviewed_at=datetime.fromisoformat(row["reviewed_at"])
            if row["reviewed_at"]
            else None,
        )

    async def list_memory_proposals(self, status: str | None = None) -> list[MemoryProposal]:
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
                reviewed_at=datetime.fromisoformat(r["reviewed_at"])
                if r["reviewed_at"]
                else None,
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

    async def create_client_review_card(self, card: ClientReviewCard) -> ClientReviewCard:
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

