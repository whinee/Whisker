"""₱0 Proportional Impulse-Buy Cooling-Off Vault.

Enforces a strict cooling-off waiting period (9 days unresearched, 5 days audited),
scales cooldown duration proportionally by price, implements exact rounding
(nearest day if >= 12h remaining, next hour if < 12h), persists items through
SQLModel tables created by Alembic migrations, and prevents bypass while cooling off.
"""

from __future__ import annotations

import math
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy import Engine
from sqlmodel import Session, select

try:
    from whisker.core.models import KanbanCard
except ImportError:
    from src.core.models import KanbanCard

from ..db import EngineManager
from .models import CoolingOffItem, utc

VaultItemRow = CoolingOffItem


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

    def to_kanban_card(self) -> KanbanCard:
        """Constructs a WhiskerWork KanbanCard tracking this cooling-off vault candidate."""
        symbol = "$" if self.currency == "USD" else "₱"
        research_tag = "Audited (5d base)" if self.researched else "Unresearched (9d base)"
        status_map = {
            "cooling_off": "in_progress",
            "unlocked": "done",
            "rejected": "cancelled",
        }
        card_status = status_map.get(self.status, "backlog")
        return KanbanCard(
            title=f"Cooling-Off: {self.title} ({symbol}{self.price:.2f})",
            description=(
                f"**₱0 Cooling-Off Vault Candidate**\n\n"
                f"- **Item:** {self.title}\n"
                f"- **Price:** {symbol}{self.price:.2f} {self.currency}\n"
                f"- **Discipline:** {research_tag}\n"
                f"- **Vault ID:** {self.item_id}\n"
                f"- **Cooldown Until:** {self.cooldown_until.isoformat()}\n"
                f"- **Status:** {self.status}\n"
                f"- **Link:** [{self.url}]({self.url})\n"
                f"- **Notes:** {self.notes or 'None'}\n"
            ),
            status=card_status,
            priority="medium",
            assigned_tier="tier_1",
            created_at=self.created_at,
            updated_at=self.unlocked_at or self.created_at,
        )


def calculate_cooldown_duration(
    price: float,
    researched: bool = False,
    base_reference_price: float = 1000.0,
) -> timedelta:
    """Calculates cooldown duration: 9 days unresearched, 5 days audited, scaled proportionally by price."""
    base_days = 5.0 if researched else 9.0
    effective_price = max(0.0, price)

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
    """SQLModel-backed vault for impulse-buy candidates enforcing cooling-off timers and bypass protection."""

    def __init__(self, db_path: str | Path | None = None, *, engine: Engine | None = None) -> None:
        """Use ``engine`` when given, typically the shared core engine. Otherwise open the
        database at ``db_path`` or at ``WHISKER_DATABASE_URL`` through ``EngineManager``.
        """
        if engine is not None:
            self._manager: EngineManager | None = None
            self._engine = engine
            self.db_path = str(engine.url)
        else:
            self._manager = EngineManager(path=db_path)
            self._engine = self._manager.engine
            self.db_path = self._manager.url

    def close(self) -> None:
        if self._manager is not None:
            self._manager.dispose()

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

        row = VaultItemRow(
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
        with Session(self._engine) as session:
            session.add(row)
            session.commit()
            item = self._row_to_item(row)

        return item

    def get_item(self, item_id: str) -> VaultItem | None:
        with Session(self._engine) as session:
            row = session.get(VaultItemRow, item_id)
            if not row:
                return None
            return self._row_to_item(row)

    def list_items(self, status: str | None = None) -> list[VaultItem]:
        with Session(self._engine) as session:
            stmt = select(VaultItemRow).order_by(VaultItemRow.created_at.desc())
            if status is not None:
                stmt = select(VaultItemRow).where(VaultItemRow.status == status).order_by(VaultItemRow.created_at.desc())
            rows = session.exec(stmt).all()
            return [self._row_to_item(row) for row in rows]

    def create_whiskerwork_card(self, item_id: str) -> KanbanCard:
        """Builds a WhiskerWork KanbanCard for a vault item."""
        item = self.get_item(item_id)
        if not item:
            raise KeyError(f"Item not found: {item_id}")
        return item.to_kanban_card()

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

        with Session(self._engine) as session:
            row = session.get(VaultItemRow, item_id)
            if row is not None:
                row.status = "unlocked"
                row.unlocked_at = current_time
                session.add(row)
                session.commit()

        return self.get_item(item_id)  # type: ignore[return-value]

    def reject_item(self, item_id: str, reason: str = "") -> VaultItem:
        """Marks an item as rejected/cancelled (decided against purchase during cooling off)."""
        item = self.get_item(item_id)
        if not item:
            raise KeyError(f"Item not found: {item_id}")

        notes = f"{item.notes} [Rejected: {reason}]".strip() if reason else item.notes
        with Session(self._engine) as session:
            row = session.get(VaultItemRow, item_id)
            if row is not None:
                row.status = "rejected"
                row.notes = notes
                session.add(row)
                session.commit()

        return self.get_item(item_id)  # type: ignore[return-value]

    def _row_to_item(self, row: VaultItemRow) -> VaultItem:
        unlocked_at = utc(row.unlocked_at) if row.unlocked_at is not None else None
        return VaultItem(
            item_id=row.item_id,
            title=row.title,
            price=row.price,
            currency=row.currency,
            url=row.url,
            researched=row.researched,
            notes=row.notes,
            created_at=utc(row.created_at),
            cooldown_until=utc(row.cooldown_until),
            status=row.status,
            unlocked_at=unlocked_at,
        )
