"""SQLModel tables for the finance module (MariBank, subscriptions, cooling-off vault).

Schema changes go through the unified Alembic tree in ``alembic/``. Never
create these tables with ad-hoc DDL.
"""

from __future__ import annotations

import re
from datetime import UTC, datetime
from typing import Any, ClassVar

from pydantic import field_validator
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
    item_id: str = Field(
        foreign_key="cooling_off_items.item_id", index=True, ondelete="CASCADE"
    )
    action: str = Field(index=True)
    timestamp: datetime = Field(sa_type=DateTime(timezone=True))
    operator: str = "system"
    notes: str = ""


# Alias for backward compatibility
VaultItemRow = CoolingOffItem


def mask_card_number(card: str) -> str:
    """Enforces RA 10173 data minimization by masking all but the last 4 digits of a card number."""
    raw = card.strip()
    digits = re.sub(r"\D", "", raw)
    if len(digits) < 4:
        return "*" * len(raw) if raw else "****"
    last_four = digits[-4:]
    if "-" in raw:
        parts = raw.split("-")
        masked_parts = ["*" * len(p) for p in parts[:-1]] + [
            parts[-1][-4:] if len(parts[-1]) >= 4 else last_four
        ]
        return "-".join(masked_parts)
    if " " in raw:
        parts = raw.split(" ")
        masked_parts = ["*" * len(p) for p in parts[:-1]] + [
            parts[-1][-4:] if len(parts[-1]) >= 4 else last_four
        ]
        return " ".join(masked_parts)
    return "*" * (len(digits) - 4) + last_four


class PaymentCard(SQLModel):
    """Payment card record enforcing RA 10173 data minimization."""

    card_id: str
    cardholder_name: str
    card_number: str
    card_type: str = "debit"
    bank: str = "MariBank"
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    @field_validator("card_number", mode="before")
    @classmethod
    def _validate_card_number(cls, v: Any) -> str:
        return mask_card_number(str(v))

    def __init__(self, **data: Any) -> None:
        if "card_number" in data:
            data["card_number"] = mask_card_number(str(data["card_number"]))
        super().__init__(**data)


class ExpenseBreakdown(SQLModel):
    """Monthly recurring expense breakdown by category."""

    category: str
    total_amount: float
    transaction_count: int
    percentage: float


class WeeklySpendingVariance(SQLModel):
    """Weekly spending variance metric."""

    current_week_spend: float
    previous_week_spend: float
    variance_amount: float
    variance_percentage: float
    trend: str  # "increased", "decreased", "stable"
    calculated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))


class EmergencyBufferMetric(SQLModel):
    """Emergency cash buffer health metric with visual runway gauge."""

    current_balance: float
    monthly_burn_rate: float
    runway_months: float
    status: str  # "critical", "warning", "healthy", "robust"
    visual_gauge: str


class StipendInvoiceRecord(SQLModel):
    """Student stipend & freelance invoice ledger record."""

    invoice_id: str
    source_or_client: str
    amount: float
    currency: str = "PHP"
    due_date: datetime
    status: str = "pending"  # "pending", "paid", "overdue"
    invoice_type: str = "stipend"  # "stipend", "freelance"
    reminder_sent: bool = False
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
