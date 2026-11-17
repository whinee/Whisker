"""Subscription and Free-Trial Alarm Manager.

Tracks active trials and recurring bills, detects renewal notifications,
and schedules/emits high-priority alerts at T-72h, T-24h, and T-2h via ntfy
and WhiskerWork Kanban cards with direct cancellation links.
"""

from __future__ import annotations

import re
import sqlite3
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from src.core.models import KanbanCard
from src.sync.conflicts import send_ntfy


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
        self._conn = sqlite3.connect(self.db_path)
        self._conn.row_factory = sqlite3.Row
        self._init_db()

    def _init_db(self) -> None:
        with self._conn:
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS subscriptions (
                    item_id TEXT PRIMARY KEY,
                    service_name TEXT NOT NULL,
                    cost REAL NOT NULL,
                    currency TEXT NOT NULL,
                    renewal_date TEXT NOT NULL,
                    is_free_trial INTEGER NOT NULL,
                    cancellation_url TEXT NOT NULL,
                    billing_cycle TEXT NOT NULL,
                    notified_72h INTEGER NOT NULL DEFAULT 0,
                    notified_24h INTEGER NOT NULL DEFAULT 0,
                    notified_2h INTEGER NOT NULL DEFAULT 0,
                    created_at TEXT NOT NULL
                );
                """
            )

    def close(self) -> None:
        self._conn.close()

    def add_subscription(self, item: SubscriptionItem) -> SubscriptionItem:
        with self._conn:
            self._conn.execute(
                """
                INSERT OR REPLACE INTO subscriptions (
                    item_id, service_name, cost, currency, renewal_date,
                    is_free_trial, cancellation_url, billing_cycle,
                    notified_72h, notified_24h, notified_2h, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    item.item_id,
                    item.service_name,
                    item.cost,
                    item.currency,
                    item.renewal_date.isoformat(),
                    1 if item.is_free_trial else 0,
                    item.cancellation_url,
                    item.billing_cycle,
                    1 if item.notified_72h else 0,
                    1 if item.notified_24h else 0,
                    1 if item.notified_2h else 0,
                    item.created_at.isoformat(),
                ),
            )
        return item

    def get_subscription(self, item_id: str) -> SubscriptionItem | None:
        cursor = self._conn.execute(
            "SELECT * FROM subscriptions WHERE item_id = ?;",
            (item_id,),
        )
        row = cursor.fetchone()
        if not row:
            return None
        return SubscriptionItem(
            item_id=row["item_id"],
            service_name=row["service_name"],
            cost=float(row["cost"]),
            currency=row["currency"],
            renewal_date=datetime.fromisoformat(row["renewal_date"]),
            is_free_trial=bool(row["is_free_trial"]),
            cancellation_url=row["cancellation_url"],
            billing_cycle=row["billing_cycle"],
            notified_72h=bool(row["notified_72h"]),
            notified_24h=bool(row["notified_24h"]),
            notified_2h=bool(row["notified_2h"]),
            created_at=datetime.fromisoformat(row["created_at"]),
        )

    def list_subscriptions(self) -> list[SubscriptionItem]:
        cursor = self._conn.execute("SELECT * FROM subscriptions ORDER BY renewal_date ASC;")
        items: list[SubscriptionItem] = []
        for row in cursor.fetchall():
            items.append(
                SubscriptionItem(
                    item_id=row["item_id"],
                    service_name=row["service_name"],
                    cost=float(row["cost"]),
                    currency=row["currency"],
                    renewal_date=datetime.fromisoformat(row["renewal_date"]),
                    is_free_trial=bool(row["is_free_trial"]),
                    cancellation_url=row["cancellation_url"],
                    billing_cycle=row["billing_cycle"],
                    notified_72h=bool(row["notified_72h"]),
                    notified_24h=bool(row["notified_24h"]),
                    notified_2h=bool(row["notified_2h"]),
                    created_at=datetime.fromisoformat(row["created_at"]),
                )
            )
        return items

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
            if any(k in lower_url for k in ("cancel", "manage", "subscription", "billing", "account", "unsubscribe")):
                cancellation_url = url
                break
        if not cancellation_url and urls:
            cancellation_url = urls[0]

        # Extract service name
        service_name = ""
        if subject:
            cleaned_subj = re.sub(r"(?i)^(fwd|re|notice|alert):\s*", "", subject).strip()
            service_name = cleaned_subj
        elif sender and "@" in sender:
            service_name = sender.split("@")[-1].split(".")[0].capitalize()
        else:
            service_name = "Unknown Service"

        # Determine cost and currency if not passed
        extracted_cost = cost or 0.0
        extracted_currency = currency
        if cost is None:
            usd_match = re.search(r"(?:\$|USD)\s*([0-9]+(?:\.[0-9]{2})?)", combined, re.IGNORECASE)
            php_match = re.search(r"(?:₱|PHP)\s*([0-9]+(?:\.[0-9]{2})?)", combined, re.IGNORECASE)
            if usd_match:
                extracted_cost = float(usd_match.group(1))
                extracted_currency = "USD"
            elif php_match:
                extracted_cost = float(php_match.group(1))
                extracted_currency = "PHP"

        # Determine renewal date if not passed
        extracted_renewal = renewal_date
        if extracted_renewal is None:
            # Check for ISO or YYYY-MM-DD
            date_match = re.search(r"([0-9]{4}-[0-9]{2}-[0-9]{2})", combined)
            if date_match:
                extracted_renewal = datetime.fromisoformat(f"{date_match.group(1)}T00:00:00+00:00")
            else:
                # Default to 3 days from now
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
        subscriptions = self.list_subscriptions()

        for sub in subscriptions:
            # Target alert thresholds: T-72h, T-24h, T-2h
            t_72 = sub.renewal_date - timedelta(hours=72)
            t_24 = sub.renewal_date - timedelta(hours=24)
            t_2 = sub.renewal_date - timedelta(hours=2)

            updates: dict[str, Any] = {}

            # T-72h check
            if current_time >= t_72 and not sub.notified_72h and current_time < sub.renewal_date:
                alert = self._dispatch_alert(sub, "T-72h", current_time)
                alerts_emitted.append(alert)
                updates["notified_72h"] = 1
                sub.notified_72h = True

            # T-24h check
            if current_time >= t_24 and not sub.notified_24h and current_time < sub.renewal_date:
                alert = self._dispatch_alert(sub, "T-24h", current_time)
                alerts_emitted.append(alert)
                updates["notified_24h"] = 1
                sub.notified_24h = True

            # T-2h check
            if current_time >= t_2 and not sub.notified_2h and current_time < sub.renewal_date:
                alert = self._dispatch_alert(sub, "T-2h", current_time)
                alerts_emitted.append(alert)
                updates["notified_2h"] = 1
                sub.notified_2h = True

            if updates:
                set_clauses = ", ".join(f"{col} = ?" for col in updates)
                params = list(updates.values()) + [sub.item_id]
                with self._conn:
                    self._conn.execute(
                        f"UPDATE subscriptions SET {set_clauses} WHERE item_id = ?;",
                        params,
                    )

        return alerts_emitted

    def _dispatch_alert(self, sub: SubscriptionItem, stage: str, now: datetime) -> RenewalAlert:
        label = "Free Trial Expiration" if sub.is_free_trial else "Subscription Renewal"
        time_msg = "3 days" if stage == "T-72h" else ("24 hours" if stage == "T-24h" else "2 hours")
        symbol = "$" if sub.currency == "USD" else "₱"

        title = f"[{stage}] {label}: {sub.service_name}"
        message = (
            f"Alert: {sub.service_name} will renew in {time_msg} ({sub.renewal_date.isoformat()}).\n"
            f"Amount: {symbol}{sub.cost:.2f} {sub.currency}\n"
            f"Direct Cancellation Link: {sub.cancellation_url}"
        )

        # 1. Send ntfy notification
        try:
            self.ntfy_sender(self.ntfy_base_url, self.ntfy_topic, title, message)
        except (OSError, RuntimeError, ValueError) as err:
            # Prevent network failures from crashing alarm scheduling
            _ = err

        # 2. Build WhiskerWork KanbanCard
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
