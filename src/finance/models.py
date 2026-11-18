"""SQLModel tables for the finance module (MariBank, subscriptions, cooling-off vault).

Schema changes go through the unified Alembic tree in ``alembic/``. Never
create these tables with ad-hoc DDL.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any, ClassVar

from sqlalchemy import DateTime
from sqlmodel import Field, SQLModel


def utc(value: datetime) -> datetime:
    """Returns a timezone-aware UTC datetime. SQLite drops tzinfo, so reads pass through this."""
    if value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value.astimezone(UTC)


class MariBankAccount(SQLModel, table=True):
    """Single-row MariBank balance (id is always 1)."""

    __tablename__ = "maribank_account"
    __table_args__: ClassVar[dict[str, Any]] = {"extend_existing": True}

    id: int = Field(default=1, primary_key=True)
    balance: float
    updated_at: datetime = Field(sa_type=DateTime(timezone=True))


class MariBankTransaction(SQLModel, table=True):
    """Expense deducted from the MariBank balance, parsed from an email receipt."""

    __tablename__ = "maribank_transactions"
    __table_args__: ClassVar[dict[str, Any]] = {"extend_existing": True}

    id: int | None = Field(default=None, primary_key=True)
    transaction_id: str = ""
    merchant: str
    amount: float
    currency: str
    timestamp: datetime = Field(sa_type=DateTime(timezone=True))
    category: str
    raw_subject: str = ""
    source: str
    created_at: datetime = Field(sa_type=DateTime(timezone=True))


class SubscriptionRow(SQLModel, table=True):
    """Free trial or recurring bill tracked for T-72h, T-24h, and T-2h alarms."""

    __tablename__ = "subscriptions"
    __table_args__: ClassVar[dict[str, Any]] = {"extend_existing": True}

    item_id: str = Field(primary_key=True)
    service_name: str
    cost: float
    currency: str
    renewal_date: datetime = Field(sa_type=DateTime(timezone=True), index=True)
    is_free_trial: bool
    cancellation_url: str
    billing_cycle: str
    notified_72h: bool = False
    notified_24h: bool = False
    notified_2h: bool = False
    created_at: datetime = Field(sa_type=DateTime(timezone=True))


class CoolingOffItem(SQLModel, table=True):
    """Impulse-buy candidate held in the cooling-off vault."""

    __tablename__ = "cooling_off_items"
    __table_args__: ClassVar[dict[str, Any]] = {"extend_existing": True}

    item_id: str = Field(primary_key=True)
    title: str
    price: float
    currency: str = "PHP"
    url: str = ""
    researched: bool = False
    notes: str = ""
    created_at: datetime = Field(sa_type=DateTime(timezone=True))
    cooldown_until: datetime = Field(sa_type=DateTime(timezone=True))
    status: str = Field(default="cooling_off", index=True)
    unlocked_at: datetime | None = Field(default=None, sa_type=DateTime(timezone=True))


class CoolingOffAuditLog(SQLModel, table=True):
    """Audit log of actions performed on cooling-off vault items."""

    __tablename__ = "cooling_off_audit_log"
    __table_args__: ClassVar[dict[str, Any]] = {"extend_existing": True}

    id: int | None = Field(default=None, primary_key=True)
    item_id: str = Field(foreign_key="cooling_off_items.item_id", index=True, ondelete="CASCADE")
    action: str = Field(index=True)
    timestamp: datetime = Field(sa_type=DateTime(timezone=True))
    operator: str = "system"
    notes: str = ""


# Alias for backward compatibility
VaultItemRow = CoolingOffItem

