"""Subscription and Free-Trial Alarm Manager.

Tracks active trials and recurring bills, detects renewal notifications,
and schedules/emits high-priority alerts at T-72h, T-24h, and T-2h via ntfy
and WhiskerWork Kanban cards with direct cancellation links.
Persistence uses SQLModel tables created by the finance Alembic migrations.
"""

from __future__ import annotations

import re
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from sqlmodel import Session, select

try:
    from whisker.core.models import KanbanCard
except ImportError:
    from src.core.models import KanbanCard
try:
    from whisker.sync.conflicts import send_ntfy
except ImportError:
    from src.sync.conflicts import send_ntfy

from .db import make_engine, migrate
from .models import SubscriptionRow, utc


@dataclass
class SubscriptionItem:
    """Subscription or free-trial item tracked for upcoming renewal alarms."""

    item_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    service_name: str = ""
    cost: float = 0.0
    currency: str = "PHP"
    renewal_date: datetime = field(default_factory=lambda: datetime.now(UTC))
    is_free_trial: bool = False
    cancellation_url: str = ""
    billing_cycle: str = "monthly"
    notified_72h: bool = False
    notified_48h: bool = False
    notified_24h: bool = False
    notified_2h: bool = False
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))


@dataclass(frozen=True)
class RenewalAlert:
    """An emitted renewal notification event."""

    alert_stage: str  # "T-72h", "T-24h", "T-2h"
    subscription_id: str
    service_name: str
    amount: float
    currency: str
    renewal_date: datetime
    cancellation_url: str
    card: KanbanCard
    emitted_at: datetime = field(default_factory=lambda: datetime.now(UTC))


class SubscriptionAlarmManager:
    """Manages active subscriptions and trials, emitting T-72h, T-24h, T-2h alerts."""

    TRIAL_PATTERNS: tuple[re.Pattern[str], ...] = (
        re.compile(r"free\s*trial", re.IGNORECASE),
        re.compile(r"trial\s*period", re.IGNORECASE),
        re.compile(r"trial\s*ends", re.IGNORECASE),
    )

    RENEWAL_PATTERNS: tuple[re.Pattern[str], ...] = (
        re.compile(r"renews\s*automatically", re.IGNORECASE),
        re.compile(r"automatic\s*renewal", re.IGNORECASE),
        re.compile(r"recurring\s*charge", re.IGNORECASE),
        re.compile(r"recurring\s*payment", re.IGNORECASE),
        re.compile(r"upcoming\s*charge", re.IGNORECASE),
        re.compile(r"subscription\s*renewal", re.IGNORECASE),
    )

    URL_PATTERN = re.compile(r"https?://[^\s<>\"'()]+", re.IGNORECASE)

    def __init__(
        self,
        db_path: str | Path | None = None,
        ntfy_base_url: str = "http://127.0.0.1:8003",
        ntfy_topic: str = "subscriptions",
        ntfy_sender: Callable[..., Any] | None = None,
    ) -> None:
        self.db_path = str(db_path) if db_path else ":memory:"
        self.ntfy_base_url = ntfy_base_url
        self.ntfy_topic = ntfy_topic
        self.ntfy_sender = ntfy_sender or send_ntfy
        self._engine = make_engine(db_path)
        self._notified_48h: set[str] = set()
        migrate(self._engine)

    def close(self) -> None:
        self._engine.dispose()

    def add_subscription(self, item: SubscriptionItem) -> SubscriptionItem:
        with Session(self._engine) as session:
            existing = session.get(SubscriptionRow, item.item_id)
            if existing is None:
                existing = SubscriptionRow(
                    item_id=item.item_id,
                    service_name=item.service_name,
                    cost=item.cost,
                    currency=item.currency,
                    renewal_date=item.renewal_date,
                    is_free_trial=item.is_free_trial,
                    cancellation_url=item.cancellation_url,
                    billing_cycle=item.billing_cycle,
                    notified_72h=item.notified_72h,
                    notified_24h=item.notified_24h,
                    notified_2h=item.notified_2h,
                    created_at=item.created_at,
                )
            else:
                existing.service_name = item.service_name
                existing.cost = item.cost
                existing.currency = item.currency
                existing.renewal_date = item.renewal_date
                existing.is_free_trial = item.is_free_trial
                existing.cancellation_url = item.cancellation_url
                existing.billing_cycle = item.billing_cycle
                existing.notified_72h = item.notified_72h
                existing.notified_24h = item.notified_24h
                existing.notified_2h = item.notified_2h
                existing.created_at = item.created_at
            session.add(existing)
            session.commit()
        return item

    def get_subscription(self, item_id: str) -> SubscriptionItem | None:
        with Session(self._engine) as session:
            row = session.get(SubscriptionRow, item_id)
            if not row:
                return None
            return self._row_to_item(row)

    def list_subscriptions(self) -> list[SubscriptionItem]:
        with Session(self._engine) as session:
            rows = session.exec(
                select(SubscriptionRow).order_by(SubscriptionRow.renewal_date)
            ).all()
            return [self._row_to_item(row) for row in rows]

    def _row_to_item(self, row: SubscriptionRow) -> SubscriptionItem:
        return SubscriptionItem(
            item_id=row.item_id,
            service_name=row.service_name,
            cost=row.cost,
            currency=row.currency,
            renewal_date=utc(row.renewal_date),
            is_free_trial=row.is_free_trial,
            cancellation_url=row.cancellation_url,
            billing_cycle=row.billing_cycle,
            notified_72h=row.notified_72h,
            notified_24h=row.notified_24h,
            notified_2h=row.notified_2h,
            created_at=utc(row.created_at),
        )

    def detect_from_email(
        self,
        email_text: str,
        subject: str = "",
        sender: str = "",
        renewal_date: datetime | None = None,
        cost: float | None = None,
        currency: str = "PHP",
    ) -> SubscriptionItem | None:
        """Analyzes email content for trial or recurring billing signals and extracts subscription details."""
        combined = f"{sender}\n{subject}\n{email_text}"

        is_trial = any(pattern.search(combined) for pattern in self.TRIAL_PATTERNS)
        is_renewal = any(pattern.search(combined) for pattern in self.RENEWAL_PATTERNS)

        if not (is_trial or is_renewal):
            return None

        # Extract cancellation / manage subscription URL
        cancellation_url = ""
        urls = self.URL_PATTERN.findall(email_text)
        for url in urls:
            lower_url = url.lower()
            if any(
                k in lower_url
                for k in (
                    "cancel",
                    "manage",
                    "subscription",
                    "billing",
                    "account",
                    "unsubscribe",
                )
            ):
                cancellation_url = url
                break
        if not cancellation_url and urls:
            cancellation_url = urls[0]

        # Extract service name
        service_name = ""
        if subject:
            cleaned_subj = re.sub(
                r"(?i)^(fwd|re|notice|alert):\s*", "", subject
            ).strip()
            service_name = cleaned_subj
        elif sender and "@" in sender:
            service_name = sender.split("@")[-1].split(".")[0].capitalize()
        else:
            service_name = "Unknown Service"

        # Determine cost and currency if not passed
        extracted_cost = cost or 0.0
        extracted_currency = currency
        if cost is None:
            usd_match = re.search(
                r"(?:\$|USD)\s*([0-9]+(?:\.[0-9]{2})?)", combined, re.IGNORECASE
            )
            php_match = re.search(
                r"(?:₱|PHP)\s*([0-9]+(?:\.[0-9]{2})?)", combined, re.IGNORECASE
            )
            if usd_match:
                extracted_cost = float(usd_match.group(1))
                extracted_currency = "USD"
            elif php_match:
                extracted_cost = float(php_match.group(1))
                extracted_currency = "PHP"

        # Determine renewal date if not passed
        extracted_renewal = renewal_date
        if extracted_renewal is None:
            date_match = re.search(r"([0-9]{4}-[0-9]{2}-[0-9]{2})", combined)
            if date_match:
                extracted_renewal = datetime.fromisoformat(
                    f"{date_match.group(1)}T00:00:00+00:00"
                )
            else:
                extracted_renewal = datetime.now(UTC) + timedelta(days=3)

        if extracted_renewal.tzinfo is None:
            extracted_renewal = extracted_renewal.replace(tzinfo=UTC)

        item = SubscriptionItem(
            service_name=service_name,
            cost=extracted_cost,
            currency=extracted_currency,
            renewal_date=extracted_renewal,
            is_free_trial=is_trial,
            cancellation_url=cancellation_url,
            billing_cycle="monthly" if not is_trial else "trial",
        )
        return self.add_subscription(item)

    def check_and_emit_alarms(self, now: datetime | None = None) -> list[RenewalAlert]:
        """Checks tracked subscriptions and triggers T-72h, T-24h, and T-2h alerts."""
        current_time = now or datetime.now(UTC)
        if current_time.tzinfo is None:
            current_time = current_time.replace(tzinfo=UTC)

        alerts_emitted: list[RenewalAlert] = []

        with Session(self._engine) as session:
            rows = session.exec(
                select(SubscriptionRow).order_by(SubscriptionRow.renewal_date)
            ).all()
            for sub_row in rows:
                sub = self._row_to_item(sub_row)
                t_72 = sub.renewal_date - timedelta(hours=72)
                t_48 = sub.renewal_date - timedelta(hours=48)
                t_24 = sub.renewal_date - timedelta(hours=24)
                t_2 = sub.renewal_date - timedelta(hours=2)

                changed = False

                # T-72h check
                if (
                    current_time >= t_72
                    and not sub_row.notified_72h
                    and current_time < sub.renewal_date
                ):
                    alert = self._dispatch_alert(sub, "T-72h", current_time)
                    alerts_emitted.append(alert)
                    sub_row.notified_72h = True
                    changed = True

                # T-48h check (proactive 48h cancellation alert; bounded by t_24)
                if (
                    t_48 <= current_time < t_24
                    and sub.item_id not in self._notified_48h
                ):
                    alert = self._dispatch_alert(sub, "T-48h", current_time)
                    alerts_emitted.append(alert)
                    self._notified_48h.add(sub.item_id)

                # T-24h check
                if (
                    current_time >= t_24
                    and not sub_row.notified_24h
                    and current_time < sub.renewal_date
                ):
                    alert = self._dispatch_alert(sub, "T-24h", current_time)
                    alerts_emitted.append(alert)
                    sub_row.notified_24h = True
                    changed = True

                # T-2h check
                if (
                    current_time >= t_2
                    and not sub_row.notified_2h
                    and current_time < sub.renewal_date
                ):
                    alert = self._dispatch_alert(sub, "T-2h", current_time)
                    alerts_emitted.append(alert)
                    sub_row.notified_2h = True
                    changed = True

                if changed:
                    session.add(sub_row)
            session.commit()

        return alerts_emitted

    def check_proactive_cancellation_alerts(
        self,
        hours_before: int = 48,
        now: datetime | None = None,
    ) -> list[RenewalAlert]:
        """Checks for subscriptions renewing within hours_before (default 48h) and emits proactive alerts."""
        current_time = now or datetime.now(UTC)
        if current_time.tzinfo is None:
            current_time = current_time.replace(tzinfo=UTC)

        alerts_emitted: list[RenewalAlert] = []
        with Session(self._engine) as session:
            rows = session.exec(
                select(SubscriptionRow).order_by(SubscriptionRow.renewal_date)
            ).all()
            for sub_row in rows:
                sub = self._row_to_item(sub_row)
                target_window = sub.renewal_date - timedelta(hours=hours_before)
                if (
                    current_time >= target_window
                    and current_time < sub.renewal_date
                    and sub.item_id not in self._notified_48h
                ):
                    alert = self.generate_cancellation_alert(
                        sub, hours_before=hours_before, now=current_time
                    )
                    alerts_emitted.append(alert)
                    self._notified_48h.add(sub.item_id)
        return alerts_emitted

    def generate_cancellation_alert(
        self,
        sub: SubscriptionItem,
        hours_before: int = 48,
        now: datetime | None = None,
    ) -> RenewalAlert:
        """Generates a proactive cancellation alert event for a subscription."""
        current_time = now or datetime.now(UTC)
        if current_time.tzinfo is None:
            current_time = current_time.replace(tzinfo=UTC)
        stage = f"T-{hours_before}h"
        return self._dispatch_alert(sub, stage, current_time)

    def _dispatch_alert(
        self, sub: SubscriptionItem, stage: str, now: datetime
    ) -> RenewalAlert:
        label = "Free Trial Expiration" if sub.is_free_trial else "Subscription Renewal"
        if stage == "T-72h":
            time_msg = "3 days"
        elif stage == "T-48h":
            time_msg = "48 hours"
        elif stage == "T-24h":
            time_msg = "24 hours"
        elif stage == "T-2h":
            time_msg = "2 hours"
        else:
            time_msg = stage
        symbol = "$" if sub.currency == "USD" else "₱"

        title = f"[{stage}] {label}: {sub.service_name}"
        message = (
            f"Alert: {sub.service_name} will renew in {time_msg} ({sub.renewal_date.isoformat()}).\n"
            f"Amount: {symbol}{sub.cost:.2f} {sub.currency}\n"
            f"Direct Cancellation Link: {sub.cancellation_url}"
        )

        try:
            self.ntfy_sender(self.ntfy_base_url, self.ntfy_topic, title, message)
        except (OSError, RuntimeError, ValueError) as err:
            _ = err

        card = KanbanCard(
            title=f"Cancel {sub.service_name} ({stage})",
            description=(
                f"**{label} Alert ({stage})**\n\n"
                f"- **Service:** {sub.service_name}\n"
                f"- **Cost:** {symbol}{sub.cost:.2f} {sub.currency}\n"
                f"- **Renewal Date:** {sub.renewal_date.isoformat()}\n"
                f"- **Cancellation Link:** [{sub.cancellation_url}]({sub.cancellation_url})\n\n"
                f"Action required before {sub.renewal_date.strftime('%Y-%m-%d %H:%M UTC')} to avoid billing."
            ),
            status="needs_review",
            priority="high",
            assigned_tier="tier_1",
            created_at=now,
            updated_at=now,
        )

        return RenewalAlert(
            alert_stage=stage,
            subscription_id=sub.item_id,
            service_name=sub.service_name,
            amount=sub.cost,
            currency=sub.currency,
            renewal_date=sub.renewal_date,
            cancellation_url=sub.cancellation_url,
            card=card,
            emitted_at=now,
        )
