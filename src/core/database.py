"""SQLite persistence engine for Whisker headless core backend."""

from __future__ import annotations

import json
import sqlite3
import threading
import uuid
from datetime import UTC, datetime
from pathlib import Path
from types import TracebackType
from typing import Any, Self

from .models import (
    BubbledQuery,
    ChatMessage,
    ChatSession,
    ClientReviewCard,
    KanbanCard,
    MemoryProposal,
    TaskNode,
)

SCHEMA_STATEMENTS: tuple[str, ...] = (
    """
    CREATE TABLE IF NOT EXISTS chat_sessions (
        session_id TEXT PRIMARY KEY,
        title TEXT NOT NULL,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        model TEXT NOT NULL,
        metadata TEXT NOT NULL
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS chat_messages (
        message_id TEXT PRIMARY KEY,
        session_id TEXT NOT NULL REFERENCES chat_sessions(session_id) ON DELETE CASCADE,
        role TEXT NOT NULL,
        content TEXT NOT NULL,
        created_at TEXT NOT NULL,
        tokens INTEGER NOT NULL DEFAULT 0,
        redacted INTEGER NOT NULL DEFAULT 0
    );
    """,
    "CREATE INDEX IF NOT EXISTS idx_chat_messages_session_id ON chat_messages(session_id);",
    """
    CREATE TABLE IF NOT EXISTS kanban_cards (
        card_id TEXT PRIMARY KEY,
        title TEXT NOT NULL,
        description TEXT NOT NULL,
        status TEXT NOT NULL,
        priority TEXT NOT NULL,
        assigned_tier TEXT NOT NULL,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        dependencies TEXT NOT NULL
    );
    """,
    "CREATE INDEX IF NOT EXISTS idx_kanban_cards_status ON kanban_cards(status);",
    """
    CREATE TABLE IF NOT EXISTS task_nodes (
        node_id TEXT PRIMARY KEY,
        card_id TEXT NOT NULL REFERENCES kanban_cards(card_id) ON DELETE CASCADE,
        name TEXT NOT NULL,
        status TEXT NOT NULL,
        agent_assigned TEXT
    );
    """,
    "CREATE INDEX IF NOT EXISTS idx_task_nodes_card_id ON task_nodes(card_id);",
    """
    CREATE TABLE IF NOT EXISTS bubbled_queries (
        query_id TEXT PRIMARY KEY,
        root_problem TEXT NOT NULL,
        status TEXT NOT NULL,
        created_at TEXT NOT NULL,
        resolved_at TEXT,
        appeal_thoughts TEXT NOT NULL,
        resolution TEXT
    );
    """,
    "CREATE INDEX IF NOT EXISTS idx_bubbled_queries_status ON bubbled_queries(status);",
    """
    CREATE TABLE IF NOT EXISTS memory_proposals (
        proposal_id TEXT PRIMARY KEY,
        source_chunk TEXT NOT NULL,
        proposed_fact TEXT NOT NULL,
        status TEXT NOT NULL,
        created_at TEXT NOT NULL,
        reviewed_at TEXT
    );
    """,
    "CREATE INDEX IF NOT EXISTS idx_memory_proposals_status ON memory_proposals(status);",
    """
    CREATE TABLE IF NOT EXISTS client_review_cards (
        review_id TEXT PRIMARY KEY,
        repo_name TEXT NOT NULL,
        first_snapshot_at TEXT NOT NULL,
        last_snapshot_at TEXT NOT NULL,
        snapshot_count INTEGER NOT NULL,
        contract_notes TEXT NOT NULL,
        status TEXT NOT NULL,
        created_at TEXT NOT NULL,
        resolved_at TEXT,
        last_action TEXT
    );
    """,
    "CREATE INDEX IF NOT EXISTS idx_client_review_cards_status ON client_review_cards(status);",
    """
    CREATE TABLE IF NOT EXISTS client_review_audit (
        audit_id TEXT PRIMARY KEY,
        repo_name TEXT NOT NULL,
        action TEXT NOT NULL,
        timestamp TEXT NOT NULL,
        operator TEXT NOT NULL,
        notes TEXT NOT NULL
    );
    """,
    "CREATE INDEX IF NOT EXISTS idx_client_review_audit_repo ON client_review_audit(repo_name);",
)


class Database:
    """Thread-safe SQLite database manager for chat, tasks, bubbled queries, and memory proposals."""

    def __init__(self, db_path: str | Path = "whisker.db") -> None:
        self.db_path = str(db_path)
        self._lock = threading.Lock()
        if self.db_path != ":memory:" and not self.db_path.startswith("file:"):
            Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(
            self.db_path, check_same_thread=False, timeout=30.0
        )
        self._conn.row_factory = sqlite3.Row
        self._configure_pragmas()
        self.init_db()

    def _configure_pragmas(self) -> None:
        with self._lock:
            self._conn.execute("PRAGMA foreign_keys = ON;")
            if self.db_path != ":memory:" and not self.db_path.startswith("file:"):
                self._conn.execute("PRAGMA journal_mode = WAL;")
            self._conn.execute("PRAGMA busy_timeout = 5000;")

    def init_db(self) -> None:
        """Initialize database schema tables and indexes deterministically."""
        with self._lock, self._conn:
            for stmt in SCHEMA_STATEMENTS:
                self._conn.execute(stmt)

    def close(self) -> None:
        """Close SQLite database connection."""
        with self._lock:
            self._conn.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        self.close()

    # --- Chat Sessions CRUD ---

    def create_session(self, session: ChatSession) -> ChatSession:
        with self._lock, self._conn:
            self._conn.execute(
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

    def get_session(self, session_id: str) -> ChatSession | None:
        with self._lock:
            cursor = self._conn.execute(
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

    def list_sessions(self) -> list[ChatSession]:
        with self._lock:
            cursor = self._conn.execute(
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

    def delete_session(self, session_id: str) -> bool:
        with self._lock, self._conn:
            cursor = self._conn.execute(
                "DELETE FROM chat_sessions WHERE session_id = ?",
                (session_id,),
            )
            return cursor.rowcount > 0

    # --- Chat Messages CRUD ---

    def append_message(self, message: ChatMessage) -> ChatMessage:
        with self._lock, self._conn:
            self._conn.execute(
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
            self._conn.execute(
                "UPDATE chat_sessions SET updated_at = ? WHERE session_id = ?",
                (datetime.now(UTC).isoformat(), message.session_id),
            )
        return message

    def list_messages(self, session_id: str) -> list[ChatMessage]:
        with self._lock:
            cursor = self._conn.execute(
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

    def create_card(self, card: KanbanCard) -> KanbanCard:
        with self._lock, self._conn:
            self._conn.execute(
                """
                INSERT INTO kanban_cards (card_id, title, description, status, priority, assigned_tier, created_at, updated_at, dependencies)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    card.card_id,
                    card.title,
                    card.description,
                    card.status,
                    card.priority,
                    card.assigned_tier,
                    card.created_at.isoformat(),
                    card.updated_at.isoformat(),
                    json.dumps(card.dependencies),
                ),
            )
        return card

    def get_card(self, card_id: str) -> KanbanCard | None:
        with self._lock:
            cursor = self._conn.execute(
                "SELECT card_id, title, description, status, priority, assigned_tier, created_at, updated_at, dependencies FROM kanban_cards WHERE card_id = ?",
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
            created_at=datetime.fromisoformat(row["created_at"]),
            updated_at=datetime.fromisoformat(row["updated_at"]),
            dependencies=json.loads(row["dependencies"]),
        )

    def list_cards(self, status: str | None = None) -> list[KanbanCard]:
        with self._lock:
            if status is not None and status != "all":
                cursor = self._conn.execute(
                    "SELECT card_id, title, description, status, priority, assigned_tier, created_at, updated_at, dependencies FROM kanban_cards WHERE status = ? ORDER BY created_at ASC",
                    (status,),
                )
            else:
                cursor = self._conn.execute(
                    "SELECT card_id, title, description, status, priority, assigned_tier, created_at, updated_at, dependencies FROM kanban_cards ORDER BY created_at ASC"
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
                created_at=datetime.fromisoformat(r["created_at"]),
                updated_at=datetime.fromisoformat(r["updated_at"]),
                dependencies=json.loads(r["dependencies"]),
            )
            for r in rows
        ]

    def update_card(self, card_id: str, updates: dict[str, Any]) -> KanbanCard | None:
        card = self.get_card(card_id)
        if card is None:
            return None
        now_utc = datetime.now(UTC)
        title = updates.get("title", card.title)
        description = updates.get("description", card.description)
        status = updates.get("status", card.status)
        priority = updates.get("priority", card.priority)
        assigned_tier = updates.get("assigned_tier", card.assigned_tier)
        dependencies = updates.get("dependencies", card.dependencies)

        updated_card = KanbanCard(
            card_id=card.card_id,
            title=title,
            description=description,
            status=status,
            priority=priority,
            assigned_tier=assigned_tier,
            created_at=card.created_at,
            updated_at=now_utc,
            dependencies=dependencies,
        )

        with self._lock, self._conn:
            self._conn.execute(
                """
                UPDATE kanban_cards
                SET title = ?, description = ?, status = ?, priority = ?, assigned_tier = ?, updated_at = ?, dependencies = ?
                WHERE card_id = ?
                """,
                (
                    updated_card.title,
                    updated_card.description,
                    updated_card.status,
                    updated_card.priority,
                    updated_card.assigned_tier,
                    updated_card.updated_at.isoformat(),
                    json.dumps(updated_card.dependencies),
                    card_id,
                ),
            )
        return updated_card

    def update_card_status(self, card_id: str, status: str) -> KanbanCard | None:
        return self.update_card(card_id, {"status": status})

    def delete_card(self, card_id: str) -> bool:
        with self._lock, self._conn:
            cursor = self._conn.execute(
                "DELETE FROM kanban_cards WHERE card_id = ?", (card_id,)
            )
            return cursor.rowcount > 0

    def create_task_node(self, node: TaskNode) -> TaskNode:
        with self._lock, self._conn:
            self._conn.execute(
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

    def list_task_nodes(self, card_id: str) -> list[TaskNode]:
        with self._lock:
            cursor = self._conn.execute(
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

    def create_bubbled_query(self, query: BubbledQuery) -> BubbledQuery:
        with self._lock, self._conn:
            self._conn.execute(
                """
                INSERT INTO bubbled_queries (query_id, root_problem, status, created_at, resolved_at, appeal_thoughts, resolution)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    query.query_id,
                    query.root_problem,
                    query.status,
                    query.created_at.isoformat(),
                    query.resolved_at.isoformat() if query.resolved_at else None,
                    json.dumps(query.appeal_thoughts),
                    query.resolution,
                ),
            )
        return query

    def get_bubbled_query(self, query_id: str) -> BubbledQuery | None:
        with self._lock:
            cursor = self._conn.execute(
                "SELECT query_id, root_problem, status, created_at, resolved_at, appeal_thoughts, resolution FROM bubbled_queries WHERE query_id = ?",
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
        )

    def list_bubbled_queries(self, status: str | None = None) -> list[BubbledQuery]:
        with self._lock:
            if status is not None and status != "all":
                cursor = self._conn.execute(
                    "SELECT query_id, root_problem, status, created_at, resolved_at, appeal_thoughts, resolution FROM bubbled_queries WHERE status = ? ORDER BY created_at DESC",
                    (status,),
                )
            else:
                cursor = self._conn.execute(
                    "SELECT query_id, root_problem, status, created_at, resolved_at, appeal_thoughts, resolution FROM bubbled_queries ORDER BY created_at DESC"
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
            )
            for r in rows
        ]

    def append_appeal_thought(
        self, query_id: str, thought: dict[str, Any]
    ) -> BubbledQuery | None:
        query = self.get_bubbled_query(query_id)
        if query is None:
            return None
        thoughts = list(query.appeal_thoughts)
        thoughts.append(thought)
        with self._lock, self._conn:
            self._conn.execute(
                "UPDATE bubbled_queries SET appeal_thoughts = ? WHERE query_id = ?",
                (json.dumps(thoughts), query_id),
            )
        return self.get_bubbled_query(query_id)

    def resolve_bubbled_query(
        self, query_id: str, resolution: str, status: str = "resolved"
    ) -> BubbledQuery | None:
        query = self.get_bubbled_query(query_id)
        if query is None:
            return None
        resolved_at = datetime.now(UTC)
        with self._lock, self._conn:
            self._conn.execute(
                "UPDATE bubbled_queries SET resolution = ?, status = ?, resolved_at = ? WHERE query_id = ?",
                (resolution, status, resolved_at.isoformat(), query_id),
            )
        return self.get_bubbled_query(query_id)

    # --- Memory Proposals CRUD ---

    def create_memory_proposal(self, proposal: MemoryProposal) -> MemoryProposal:
        with self._lock, self._conn:
            self._conn.execute(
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

    def get_memory_proposal(self, proposal_id: str) -> MemoryProposal | None:
        with self._lock:
            cursor = self._conn.execute(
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

    def list_memory_proposals(self, status: str | None = None) -> list[MemoryProposal]:
        with self._lock:
            if status is not None and status != "all":
                cursor = self._conn.execute(
                    "SELECT proposal_id, source_chunk, proposed_fact, status, created_at, reviewed_at FROM memory_proposals WHERE status = ? ORDER BY created_at DESC",
                    (status,),
                )
            else:
                cursor = self._conn.execute(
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

    def review_memory_proposal(
        self, proposal_id: str, decision: str
    ) -> MemoryProposal | None:
        proposal = self.get_memory_proposal(proposal_id)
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
        with self._lock, self._conn:
            self._conn.execute(
                "UPDATE memory_proposals SET status = ?, reviewed_at = ? WHERE proposal_id = ?",
                (new_status, reviewed_at.isoformat(), proposal_id),
            )
        return self.get_memory_proposal(proposal_id)

    # --- Client Review Card Operations (6-Month Purge Gate) ---

    def create_client_review_card(self, card: ClientReviewCard) -> ClientReviewCard:
        with self._lock, self._conn:
            self._conn.execute(
                """
                INSERT INTO client_review_cards (
                    review_id, repo_name, first_snapshot_at, last_snapshot_at,
                    snapshot_count, contract_notes, status, created_at, resolved_at, last_action
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    card.review_id,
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

    def get_client_review_card(self, review_id: str) -> ClientReviewCard | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM client_review_cards WHERE review_id = ?;", (review_id,)
            ).fetchone()
        if row is None:
            return None
        return ClientReviewCard(
            review_id=row["review_id"],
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

    def list_client_review_cards(
        self, status: str | None = None
    ) -> list[ClientReviewCard]:
        query = "SELECT * FROM client_review_cards"
        params: list[Any] = []
        if status:
            query += " WHERE status = ?"
            params.append(status)
        query += " ORDER BY created_at DESC;"
        with self._lock:
            rows = self._conn.execute(query, params).fetchall()
        return [
            ClientReviewCard(
                review_id=row["review_id"],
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

    def record_client_review_action(
        self,
        review_id: str,
        action: str,
        operator: str,
        notes: str = "",
    ) -> ClientReviewCard | None:
        card = self.get_client_review_card(review_id)
        if card is None:
            return None

        now_iso = datetime.now(UTC).isoformat()
        audit_id = str(uuid.uuid4())
        new_status = "resolved" if action in {"extend", "purge"} else "open"

        with self._lock, self._conn:
            self._conn.execute(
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
            self._conn.execute(
                """
                INSERT INTO client_review_audit (
                    audit_id, repo_name, action, timestamp, operator, notes
                ) VALUES (?, ?, ?, ?, ?, ?);
                """,
                (audit_id, card.repo_name, action, now_iso, operator, notes),
            )

        return self.get_client_review_card(review_id)

