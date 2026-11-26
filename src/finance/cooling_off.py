"""₱0 Proportional Impulse-Buy Cooling-Off Vault.

Enforces a strict cooling-off waiting period (9 days unresearched, 5 days audited),
scales cooldown duration proportionally by price, implements exact rounding
(nearest day if >= 12h remaining, next hour if < 12h), persists items through
SQLModel tables created by Alembic migrations, and prevents bypass while cooling off.
"""

from __future__ import annotations

import math
import re
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import TracebackType
from typing import Any, Self

from sqlmodel import select

try:
    from whisker.core.models import KanbanCard
except ImportError:
    from src.core.models import KanbanCard

from ..db import AwaitableResult, EngineManager, run_sync
from ..db.engine import is_caller_awaiting
from .models import CoolingOffAuditLog, CoolingOffItem, utc

VaultItemRow = CoolingOffItem

P0_THRESHOLD: float = 0.0

ECOMMERCE_DOMAIN_PATTERNS: tuple[re.Pattern[str], ...] = (
    re.compile(
        r"https?://(?:[a-zA-Z0-9_\-]+\.)*(?:shopee|lazada|amazon|aliexpress|ebay|tiktok|shein|temu)\.[a-z\.]+",
        re.IGNORECASE,
    ),
)

POST_COOLING_QUESTIONS: tuple[str, ...] = (
    "Do you still actively want or need this item after the cooling-off period?",
    "Will purchasing this item directly advance your current projects or wellbeing?",
    "Have you checked if you already own an alternative or can solve this with tools on hand?",
    "Does this purchase fit within your available MariBank balance without dipping into your emergency buffer?",
)


def is_ecommerce_url(url: str) -> bool:
    """Detects whether a URL belongs to a tracked ecommerce shopping or checkout platform."""
    return any(p.search(url) is not None for p in ECOMMERCE_DOMAIN_PATTERNS)


def _audit(
    item_id: str, action: str, timestamp: datetime, notes: str = ""
) -> CoolingOffAuditLog:
    return CoolingOffAuditLog(
        item_id=item_id,
        action=action,
        timestamp=timestamp,
        operator="system",
        notes=notes,
    )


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
        research_tag = (
            "Audited (5d base)" if self.researched else "Unresearched (9d base)"
        )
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
    if not math.isfinite(price):
        raise ValueError("Price must be a finite number")
    base_days = 5.0 if researched else 9.0
    effective_price = max(0.0, price)

    if effective_price > base_reference_price:
        scale = 1.0 + (
            (effective_price - base_reference_price) / (base_reference_price * 2.0)
        )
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

    def __init__(
        self, db_path: str | Path | None = None, *, url: str | None = None
    ) -> None:
        """Open the async engine for ``WHISKER_DATABASE_URL``, or for ``db_path`` when the variable is unset."""
        self._manager = EngineManager(
            path=str(db_path) if db_path is not None else None, url=url
        )
        self._engine = self._manager.engine
        self.db_path = self._manager.url

    async def aclose(self) -> None:
        await self._manager.dispose()

    def close(self) -> Any:
        return AwaitableResult(run_sync(self.aclose()))

    async def __aenter__(self) -> Self:
        return self

    async def __aexit__(
        self,
        exc_type: type[BaseException] | None,
        exc_val: BaseException | None,
        exc_tb: TracebackType | None,
    ) -> None:
        await self.aclose()

    async def a_add_item(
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
        async with self._manager.session() as session:
            session.add(row)
            await session.flush()
            session.add(_audit(item_id, "add", created))
            await session.commit()
            item = self._row_to_item(row)

        return item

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
    ) -> Any:
        return AwaitableResult(
            run_sync(
                self.a_add_item(
                    title=title,
                    price=price,
                    currency=currency,
                    url=url,
                    researched=researched,
                    notes=notes,
                    now=now,
                    base_reference_price=base_reference_price,
                )
            )
        )

    async def a_create_lock(self, *args: Any, **kwargs: Any) -> VaultItem:
        return await self.a_add_item(*args, **kwargs)

    def create_lock(self, *args: Any, **kwargs: Any) -> Any:
        return AwaitableResult(run_sync(self.a_create_lock(*args, **kwargs)))

    async def a_get_item(self, item_id: str) -> VaultItem | None:
        async with self._manager.session() as session:
            row = await session.get(VaultItemRow, item_id)
            if not row:
                return None
            return self._row_to_item(row)

    def get_item(self, item_id: str) -> Any:
        return AwaitableResult(run_sync(self.a_get_item(item_id)))

    async def a_list_items(self, status: str | None = None) -> list[VaultItem]:
        async with self._manager.session() as session:
            stmt = select(VaultItemRow).order_by(VaultItemRow.created_at.desc())
            if status is not None:
                stmt = (
                    select(VaultItemRow)
                    .where(VaultItemRow.status == status)
                    .order_by(VaultItemRow.created_at.desc())
                )
            res = await session.exec(stmt)
            rows = res.all()
            return [self._row_to_item(row) for row in rows]

    def list_items(self, status: str | None = None) -> Any:
        return AwaitableResult(run_sync(self.a_list_items(status=status)))

    async def a_get_active_locks(self) -> list[VaultItem]:
        return await self.a_list_items(status="cooling_off")

    def get_active_locks(self) -> Any:
        return AwaitableResult(run_sync(self.a_get_active_locks()))

    async def a_create_whiskerwork_card(self, item_id: str) -> KanbanCard:
        """Builds a WhiskerWork KanbanCard for a vault item."""
        item = await self.a_get_item(item_id)
        if not item:
            raise KeyError(f"Item not found: {item_id}")
        return item.to_kanban_card()

    def create_whiskerwork_card(self, item_id: str) -> Any:
        return AwaitableResult(run_sync(self.a_create_whiskerwork_card(item_id)))

    async def a_get_remaining_cooldown(
        self, item_id: str, now: datetime | None = None
    ) -> timedelta:
        """Returns the rounded remaining cooldown duration for the given item."""
        item = await self.a_get_item(item_id)
        if not item:
            raise KeyError(f"Item not found: {item_id}")

        current_time = now or datetime.now(UTC)
        if current_time.tzinfo is None:
            current_time = current_time.replace(tzinfo=UTC)

        raw_remaining = item.cooldown_until - current_time
        return round_remaining_cooldown(raw_remaining)

    def get_remaining_cooldown(self, item_id: str, now: datetime | None = None) -> Any:
        return AwaitableResult(
            run_sync(self.a_get_remaining_cooldown(item_id, now=now))
        )

    async def a_is_cooling_off(self, item_id: str, now: datetime | None = None) -> bool:
        """Checks if the item is still in active cooling-off status."""
        item = await self.a_get_item(item_id)
        if not item:
            raise KeyError(f"Item not found: {item_id}")
        if item.status != "cooling_off":
            return False

        current_time = now or datetime.now(UTC)
        if current_time.tzinfo is None:
            current_time = current_time.replace(tzinfo=UTC)

        return current_time < item.cooldown_until

    def is_cooling_off(self, item_id: str, now: datetime | None = None) -> Any:
        """Return a coroutine when awaited, or a plain bool when called synchronously."""
        coro = self.a_is_cooling_off(item_id, now=now)
        if is_caller_awaiting():
            return coro
        return run_sync(coro)

    async def a_attempt_unlock(
        self, item_id: str, now: datetime | None = None
    ) -> VaultItem:
        """Attempts to unlock an item. Prevents bypass and raises CoolingOffActiveError if cooldown is active."""
        item = await self.a_get_item(item_id)
        if not item:
            raise KeyError(f"Item not found: {item_id}")

        if item.status == "unlocked":
            return item

        if item.status == "rejected":
            raise PermissionError(f"Cannot unlock rejected candidate '{item.title}'")

        current_time = now or datetime.now(UTC)
        if current_time.tzinfo is None:
            current_time = current_time.replace(tzinfo=UTC)

        if current_time < item.cooldown_until:
            remaining = round_remaining_cooldown(item.cooldown_until - current_time)
            unit_str = (
                f"{remaining.days} day(s)"
                if remaining.days > 0
                else f"{int(remaining.total_seconds() // 3600)} hour(s)"
            )
            raise CoolingOffActiveError(
                f"Bypass prevented: Item '{item.title}' is locked in cooling-off vault. "
                f"Mandatory waiting period active with {unit_str} remaining (until {item.cooldown_until.isoformat()})."
            )

        async with self._manager.session() as session:
            row = await session.get(VaultItemRow, item_id)
            if row is not None:
                row.status = "unlocked"
                row.unlocked_at = current_time
                session.add(row)
                session.add(_audit(item_id, "unlock", current_time))
                await session.commit()

        updated = await self.a_get_item(item_id)
        assert updated is not None
        return updated

    def attempt_unlock(self, item_id: str, now: datetime | None = None) -> Any:
        return AwaitableResult(run_sync(self.a_attempt_unlock(item_id, now=now)))

    async def a_reject_item(self, item_id: str, reason: str = "") -> VaultItem:
        """Marks an item as rejected/cancelled (decided against purchase during cooling off)."""
        item = await self.a_get_item(item_id)
        if not item:
            raise KeyError(f"Item not found: {item_id}")

        notes = f"{item.notes} [Rejected: {reason}]".strip() if reason else item.notes
        async with self._manager.session() as session:
            row = await session.get(VaultItemRow, item_id)
            if row is not None:
                row.status = "rejected"
                row.notes = notes
                session.add(row)
                session.add(_audit(item_id, "reject", datetime.now(UTC), notes=reason))
                await session.commit()

        updated = await self.a_get_item(item_id)
        assert updated is not None
        return updated

    def reject_item(self, item_id: str, reason: str = "") -> Any:
        return AwaitableResult(run_sync(self.a_reject_item(item_id, reason=reason)))

    async def a_get_locked_balance(self) -> float:
        """Sums the price of all items currently locked in the cooling-off vault."""
        async with self._manager.session() as session:
            stmt = select(VaultItemRow).where(VaultItemRow.status == "cooling_off")
            res = await session.exec(stmt)
            rows = res.all()
            return sum(row.price for row in rows)

    def get_locked_balance(self) -> float:
        return float(run_sync(self.a_get_locked_balance()))

    async def a_get_available_balance(self, total_balance: float) -> float:
        """Calculates balance available after deducting funds locked in cooling-off vault."""
        locked = await self.a_get_locked_balance()
        return max(0.0, total_balance - locked)

    def get_available_balance(self, total_balance: float) -> float:
        return float(run_sync(self.a_get_available_balance(total_balance)))

    async def a_intercept_link(
        self,
        url: str,
        title: str = "",
        price: float = 0.0,
        currency: str = "PHP",
        researched: bool = False,
        notes: str = "",
        now: datetime | None = None,
    ) -> tuple[bool, VaultItem | None]:
        """Intercepts an ecommerce shopping link and holds it in the cooling vault."""
        if not url.startswith(("http://", "https://")):
            raise ValueError(f"Invalid ecommerce URL scheme: {url}")

        if not is_ecommerce_url(url):
            return False, None

        item_title = title.strip()
        if not item_title:
            # Extract domain name as title fallback
            match = re.search(r"https?://(?:www\.)?([^/]+)", url)
            domain = match.group(1) if match else "Ecommerce"
            item_title = f"{domain.capitalize()} Intercepted Item"

        vault_notes = notes.strip()
        if not vault_notes:
            vault_notes = f"Intercepted from ecommerce checkout: {url}"

        item = await self.a_add_item(
            title=item_title,
            price=price,
            currency=currency,
            url=url,
            researched=researched,
            notes=vault_notes,
            now=now,
        )
        return True, item

    def intercept_link(
        self,
        url: str,
        title: str = "",
        price: float = 0.0,
        currency: str = "PHP",
        researched: bool = False,
        notes: str = "",
        now: datetime | None = None,
    ) -> tuple[bool, VaultItem | None]:
        return run_sync(  # type: ignore[no-any-return]
            self.a_intercept_link(
                url=url,
                title=title,
                price=price,
                currency=currency,
                researched=researched,
                notes=notes,
                now=now,
            )
        )

    async def a_get_reflection_prompt(
        self, item_id: str, now: datetime | None = None
    ) -> dict[str, Any]:
        """Returns the structured post-cooling reflection prompt. Fails closed if cooling period is still active."""
        item = await self.a_get_item(item_id)
        if not item:
            raise KeyError(f"Item not found: {item_id}")
        if item.status == "rejected":
            raise PermissionError(
                f"Cannot request reflection for rejected candidate '{item.title}'"
            )

        current_time = now or datetime.now(UTC)
        if current_time.tzinfo is None:
            current_time = current_time.replace(tzinfo=UTC)

        if current_time < item.cooldown_until:
            remaining = round_remaining_cooldown(item.cooldown_until - current_time)
            unit_str = (
                f"{remaining.days} day(s)"
                if remaining.days > 0
                else f"{int(remaining.total_seconds() // 3600)} hour(s)"
            )
            raise CoolingOffActiveError(
                f"Bypass prevented: reflection prompt unavailable while cooling off: {unit_str} remaining (until {item.cooldown_until.isoformat()})."
            )

        return {
            "item_id": item.item_id,
            "title": item.title,
            "price": item.price,
            "currency": item.currency,
            "url": item.url,
            "status": "ready_for_reflection",
            "questions": list(POST_COOLING_QUESTIONS),
            "instructions": "Answer reflection questions honestly. Choose 'proceed' to unlock or 'reject' to cancel impulse purchase.",
        }

    def get_reflection_prompt(
        self, item_id: str, now: datetime | None = None
    ) -> dict[str, Any]:
        return run_sync(self.a_get_reflection_prompt(item_id, now=now))  # type: ignore[no-any-return]

    async def a_submit_reflection(
        self,
        item_id: str,
        reflection_notes: str | list[str] = "",
        decision: str = "proceed",
        confirm: bool | None = None,
        now: datetime | None = None,
        answers: list[str] | None = None,
    ) -> VaultItem:
        """Processes post-cooling reflection response, either unlocking the item or rejecting it."""
        all_answers = (
            answers
            if answers is not None
            else (
                reflection_notes
                if isinstance(reflection_notes, list)
                else [reflection_notes]
            )
        )
        joined_notes = "; ".join(str(a) for a in all_answers if a)
        effective_decision = decision
        if confirm is not None:
            effective_decision = "proceed" if confirm else "reject"

        if effective_decision == "reject":
            return await self.a_reject_item(
                item_id, reason=f"Post-cooling reflection cancelled: {joined_notes}"
            )

        # If proceeding, append reflection notes to record before attempting unlock
        item = await self.a_get_item(item_id)
        if not item:
            raise KeyError(f"Item not found: {item_id}")

        async with self._manager.session() as session:
            row = await session.get(VaultItemRow, item_id)
            if row is not None:
                updated_notes = (
                    f"{row.notes} [Post-cooling reflection: {joined_notes}]".strip()
                )
                row.notes = updated_notes
                session.add(row)
                await session.commit()

        return await self.a_attempt_unlock(item_id, now=now)

    def submit_reflection(
        self,
        item_id: str,
        reflection_notes: str | list[str] = "",
        decision: str = "proceed",
        confirm: bool | None = None,
        now: datetime | None = None,
        answers: list[str] | None = None,
    ) -> VaultItem:
        return run_sync(  # type: ignore[no-any-return]
            self.a_submit_reflection(
                item_id=item_id,
                reflection_notes=reflection_notes,
                decision=decision,
                confirm=confirm,
                now=now,
                answers=answers,
            )
        )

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
