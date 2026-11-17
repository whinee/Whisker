"""₱0 Proportional Impulse-Buy Cooling-Off Vault.

Enforces a strict cooling-off waiting period (9 days unresearched, 5 days audited),
scales cooldown duration proportionally by price, implements exact rounding
(nearest day if >= 12h remaining, next hour if < 12h), persists items to
cooling_off_vault.db, and prevents bypass while cooling off.
"""

from __future__ import annotations

import math
import sqlite3
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path


class CoolingOffActiveError(PermissionError):
    """Raised when an attempt is made to unlock or purchase an item while its cooling-off period is still active."""


@dataclass(frozen=True)
class VaultItem:
    """An impulse-buy candidate held in the cooling-off vault."""

    item_id: str
    title: str
    price: float
    currency: str
    url: str
    researched: bool
    notes: str
    created_at: datetime
    cooldown_until: datetime
    status: str  # "cooling_off", "unlocked", "rejected"
    unlocked_at: datetime | None = None


def calculate_cooldown_duration(
    price: float,
    researched: bool = False,
    base_reference_price: float = 1000.0,
) -> timedelta:
    """Calculates cooldown duration: 9 days unresearched, 5 days audited, scaled proportionally by price."""
    base_days = 5.0 if researched else 9.0

    # Ensure price is non-negative (₱0 threshold applies to all)
    effective_price = max(0.0, price)

    # If price exceeds base_reference_price, scale proportionally
    if effective_price > base_reference_price:
        scale = 1.0 + ((effective_price - base_reference_price) / (base_reference_price * 2.0))
        duration_days = base_days * scale
    else:
        duration_days = base_days

    return timedelta(days=duration_days)


def round_remaining_cooldown(remaining: timedelta) -> timedelta:
    """Rounds remaining cooldown duration:

    - 0 if expired (<= 0)
    - Rounded up to nearest whole day if remaining >= 12 hours
    - Rounded up to next whole hour if remaining < 12 hours
    """
    total_seconds = remaining.total_seconds()
    if total_seconds <= 0:
        return timedelta(0)

    # 12 hours in seconds = 43200
    if total_seconds >= 43200:
        days = math.ceil(total_seconds / 86400.0)
        return timedelta(days=days)
    else:
        hours = math.ceil(total_seconds / 3600.0)
        return timedelta(hours=hours)


class CoolingOffVault:
    """SQLite-backed vault for impulse-buy candidates enforcing cooling-off timers and bypass protection."""

    def __init__(self, db_path: str | Path | None = None) -> None:
        self.db_path = str(db_path) if db_path else "cooling_off_vault.db"
        self._conn = sqlite3.connect(self.db_path)
        self._conn.row_factory = sqlite3.Row
        self._init_db()

    def _init_db(self) -> None:
        with self._conn:
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS vault_items (
                    item_id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    price REAL NOT NULL,
                    currency TEXT NOT NULL,
                    url TEXT NOT NULL DEFAULT '',
                    researched INTEGER NOT NULL DEFAULT 0,
                    notes TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL,
                    cooldown_until TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'cooling_off',
                    unlocked_at TEXT
                );
                """
            )
            self._conn.execute("CREATE INDEX IF NOT EXISTS idx_vault_items_status ON vault_items(status);")

    def close(self) -> None:
        self._conn.close()

    def add_item(
        self,
        title: str,
        price: float,
        currency: str = "PHP",
        url: str = "",
        researched: bool = False,
        notes: str = "",
        now: datetime | None = None,
        base_reference_price: float = 1000.0,
    ) -> VaultItem:
        """Adds a purchase candidate to the vault and calculates its mandatory cooling-off period."""
        created = now or datetime.now(UTC)
        if created.tzinfo is None:
            created = created.replace(tzinfo=UTC)

        cooldown_delta = calculate_cooldown_duration(
            price=price,
            researched=researched,
            base_reference_price=base_reference_price,
        )
        cooldown_until = created + cooldown_delta
        item_id = str(uuid.uuid4())

        with self._conn:
            self._conn.execute(
                """
                INSERT INTO vault_items (
                    item_id, title, price, currency, url, researched, notes,
                    created_at, cooldown_until, status, unlocked_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'cooling_off', NULL);
                """,
                (
                    item_id,
                    title,
                    price,
                    currency,
                    url,
                    1 if researched else 0,
                    notes,
                    created.isoformat(),
                    cooldown_until.isoformat(),
                ),
            )

        return VaultItem(
            item_id=item_id,
            title=title,
            price=price,
            currency=currency,
            url=url,
            researched=researched,
            notes=notes,
            created_at=created,
            cooldown_until=cooldown_until,
            status="cooling_off",
            unlocked_at=None,
        )

    def get_item(self, item_id: str) -> VaultItem | None:
        cursor = self._conn.execute("SELECT * FROM vault_items WHERE item_id = ?;", (item_id,))
        row = cursor.fetchone()
        if not row:
            return None
        return self._row_to_item(row)

    def list_items(self, status: str | None = None) -> list[VaultItem]:
        if status:
            cursor = self._conn.execute("SELECT * FROM vault_items WHERE status = ? ORDER BY created_at DESC;", (status,))
        else:
            cursor = self._conn.execute("SELECT * FROM vault_items ORDER BY created_at DESC;")
        return [self._row_to_item(row) for row in cursor.fetchall()]

    def get_remaining_cooldown(self, item_id: str, now: datetime | None = None) -> timedelta:
        """Returns the rounded remaining cooldown duration for the given item."""
        item = self.get_item(item_id)
        if not item:
            raise KeyError(f"Item not found: {item_id}")

        current_time = now or datetime.now(UTC)
        if current_time.tzinfo is None:
            current_time = current_time.replace(tzinfo=UTC)

        raw_remaining = item.cooldown_until - current_time
        return round_remaining_cooldown(raw_remaining)

    def is_cooling_off(self, item_id: str, now: datetime | None = None) -> bool:
        """Checks if the item is still in active cooling-off status."""
        item = self.get_item(item_id)
        if not item:
            raise KeyError(f"Item not found: {item_id}")
        if item.status != "cooling_off":
            return False

        current_time = now or datetime.now(UTC)
        if current_time.tzinfo is None:
            current_time = current_time.replace(tzinfo=UTC)

        return current_time < item.cooldown_until

    def attempt_unlock(self, item_id: str, now: datetime | None = None) -> VaultItem:
        """Attempts to unlock an item. Prevents bypass and raises CoolingOffActiveError if cooldown is active."""
        item = self.get_item(item_id)
        if not item:
            raise KeyError(f"Item not found: {item_id}")

        if item.status == "unlocked":
            return item

        current_time = now or datetime.now(UTC)
        if current_time.tzinfo is None:
            current_time = current_time.replace(tzinfo=UTC)

        if current_time < item.cooldown_until:
            remaining = round_remaining_cooldown(item.cooldown_until - current_time)
            unit_str = f"{remaining.days} day(s)" if remaining.days > 0 else f"{int(remaining.total_seconds() // 3600)} hour(s)"
            raise CoolingOffActiveError(
                f"Bypass prevented: Item '{item.title}' is locked in cooling-off vault. "
                f"Mandatory waiting period active with {unit_str} remaining (until {item.cooldown_until.isoformat()})."
            )

        with self._conn:
            self._conn.execute(
                "UPDATE vault_items SET status = 'unlocked', unlocked_at = ? WHERE item_id = ?;",
                (current_time.isoformat(), item_id),
            )

        return self.get_item(item_id)  # type: ignore[return-value]

    def reject_item(self, item_id: str, reason: str = "") -> VaultItem:
        """Marks an item as rejected/cancelled (decided against purchase during cooling off)."""
        item = self.get_item(item_id)
        if not item:
            raise KeyError(f"Item not found: {item_id}")

        notes = f"{item.notes} [Rejected: {reason}]".strip() if reason else item.notes
        with self._conn:
            self._conn.execute(
                "UPDATE vault_items SET status = 'rejected', notes = ? WHERE item_id = ?;",
                (notes, item_id),
            )

        return self.get_item(item_id)  # type: ignore[return-value]

    def _row_to_item(self, row: sqlite3.Row) -> VaultItem:
        unlocked_at = datetime.fromisoformat(row["unlocked_at"]) if row["unlocked_at"] else None
        return VaultItem(
            item_id=row["item_id"],
            title=row["title"],
            price=float(row["price"]),
            currency=row["currency"],
            url=row["url"],
            researched=bool(row["researched"]),
            notes=row["notes"],
            created_at=datetime.fromisoformat(row["created_at"]),
            cooldown_until=datetime.fromisoformat(row["cooldown_until"]),
            status=row["status"],
            unlocked_at=unlocked_at,
        )
