"""MariBank-First Email Receipt Scraper and Balance Tracker.

Enforces MariBank as the primary payment channel, blocks GCash per security
specifications, parses transaction receipts, and tracks account balance.
Persistence uses SQLModel tables created by the finance Alembic migrations.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from sqlmodel import Session, select

from .db import make_engine, migrate
from .models import MariBankAccount, MariBankTransaction, utc


class GCashBlockedError(PermissionError):
    """Raised when an attempt is made to process or parse GCash transactions, which are SMS-blocked and banned."""


@dataclass(frozen=True)
class ReceiptTransaction:
    """Parsed financial transaction record from an email receipt."""

    merchant: str
    amount: float
    currency: str
    timestamp: datetime
    category: str
    raw_subject: str = ""
    source: str = "email"
    transaction_id: str = ""


class MariBankTracker:
    """Maintains MariBank account balance and records transaction history."""

    def __init__(self, db_path: str | Path | None = None, initial_balance: float = 0.0) -> None:
        self.db_path = str(db_path) if db_path else ":memory:"
        self._engine = make_engine(db_path)
        migrate(self._engine)
        with Session(self._engine) as session:
            if session.get(MariBankAccount, 1) is None:
                session.add(MariBankAccount(id=1, balance=initial_balance, updated_at=datetime.now(UTC)))
                session.commit()

    def get_balance(self) -> float:
        with Session(self._engine) as session:
            account = session.get(MariBankAccount, 1)
            return account.balance if account else 0.0

    def set_balance(self, new_balance: float) -> None:
        with Session(self._engine) as session:
            account = session.get(MariBankAccount, 1)
            if account is None:
                account = MariBankAccount(id=1, balance=new_balance, updated_at=datetime.now(UTC))
            account.balance = new_balance
            account.updated_at = datetime.now(UTC)
            session.add(account)
            session.commit()

    def deduct_expense(self, tx: ReceiptTransaction) -> float:
        """Deducts expense amount from MariBank balance and records the transaction."""
        now = datetime.now(UTC)
        with Session(self._engine) as session:
            account = session.get(MariBankAccount, 1)
            current = account.balance if account else 0.0
            new_balance = current - tx.amount
            if account is None:
                account = MariBankAccount(id=1, balance=new_balance, updated_at=now)
            account.balance = new_balance
            account.updated_at = now
            session.add(account)
            session.add(
                MariBankTransaction(
                    transaction_id=tx.transaction_id,
                    merchant=tx.merchant,
                    amount=tx.amount,
                    currency=tx.currency,
                    timestamp=tx.timestamp,
                    category=tx.category,
                    raw_subject=tx.raw_subject,
                    source=tx.source,
                    created_at=now,
                )
            )
            session.commit()
        return new_balance

    def list_transactions(self) -> list[ReceiptTransaction]:
        with Session(self._engine) as session:
            rows = session.exec(select(MariBankTransaction).order_by(MariBankTransaction.id)).all()
            return [
                ReceiptTransaction(
                    transaction_id=row.transaction_id,
                    merchant=row.merchant,
                    amount=row.amount,
                    currency=row.currency,
                    timestamp=utc(row.timestamp),
                    category=row.category,
                    raw_subject=row.raw_subject,
                    source=row.source,
                )
                for row in rows
            ]

    def close(self) -> None:
        self._engine.dispose()


class EmailReceiptScraper:
    """Parser for transaction confirmation emails across MariBank, Shopee, Lazada, Steam, and foreign VPS/SaaS."""

    GCASH_PATTERN = re.compile(r"\b(gcash|g-xchange|mynt)\b", re.IGNORECASE)

    # Patterns for currencies
    PHP_PATTERN = re.compile(r"(?:₱|PHP)\s*([0-9]+(?:,[0-9]{3})*(?:\.[0-9]{2})?)", re.IGNORECASE)
    USD_PATTERN = re.compile(r"(?:\$|USD)\s*([0-9]+(?:,[0-9]{3})*(?:\.[0-9]{2})?)", re.IGNORECASE)

    # Merchant detection regexes
    MARIBANK_PATTERN = re.compile(r"(?:mari\s*bank|maribank)", re.IGNORECASE)
    SHOPEE_PATTERN = re.compile(r"(?:shopee\s*vip|shopee)", re.IGNORECASE)
    LAZADA_PATTERN = re.compile(r"(?:lazada)", re.IGNORECASE)
    STEAM_PATTERN = re.compile(r"(?:steam|valve\s*corporation)", re.IGNORECASE)
    VPS_PATTERN = re.compile(
        r"(?:digitalfyre|pulsed\s*media|hetzner|ovh|linode|vultr|digitalocean|aws|amazon\s*web\s*services|github)",
        re.IGNORECASE,
    )

    def __init__(self, tracker: MariBankTracker | None = None) -> None:
        self.tracker = tracker

    def check_gcash_violation(self, text: str, subject: str = "", sender: str = "") -> None:
        combined = f"{sender}\n{subject}\n{text}"
        if self.GCASH_PATTERN.search(combined):
            raise GCashBlockedError("GCash transactions are blocked and banned per personal security policy.")

    def parse_amount_and_currency(self, text: str) -> tuple[float, str]:
        # USD check first if dollar sign or USD explicitly mentioned
        usd_match = self.USD_PATTERN.search(text)
        php_match = self.PHP_PATTERN.search(text)

        # If both exist or PHP exists, check which appears first or has precedence
        if usd_match and not php_match:
            amount_str = usd_match.group(1).replace(",", "")
            return float(amount_str), "USD"
        elif php_match and not usd_match:
            amount_str = php_match.group(1).replace(",", "")
            return float(amount_str), "PHP"
        elif usd_match and php_match:
            # Pick based on match position in text
            if usd_match.start() < php_match.start():
                amount_str = usd_match.group(1).replace(",", "")
                return float(amount_str), "USD"
            else:
                amount_str = php_match.group(1).replace(",", "")
                return float(amount_str), "PHP"

        # Fallback: look for generic decimal number
        num_match = re.search(r"([0-9]+(?:,[0-9]{3})*\.[0-9]{2})", text)
        if num_match:
            amount_str = num_match.group(1).replace(",", "")
            return float(amount_str), "PHP"

        raise ValueError("Could not extract transaction amount or currency from receipt text.")

    def parse_timestamp(self, text: str) -> datetime:
        # Search for ISO date pattern or standard date string
        iso_match = re.search(r"([0-9]{4}-[0-9]{2}-[0-9]{2}[T\s][0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]+)?(?:Z|[+-][0-9]{2}:?[0-9]{2})?)", text)
        if iso_match:
            dt_str = iso_match.group(1).replace(" ", "T")
            try:
                dt = datetime.fromisoformat(dt_str)
                if dt.tzinfo is None:
                    dt = dt.replace(tzinfo=UTC)
                return dt
            except ValueError:
                pass

        date_match = re.search(r"([0-9]{4}-[0-9]{2}-[0-9]{2})", text)
        if date_match:
            return datetime.fromisoformat(date_match.group(1) + "T00:00:00+00:00")

        # Fallback to current UTC
        return datetime.now(UTC)

    def extract_merchant_and_category(self, text: str, subject: str = "", sender: str = "") -> tuple[str, str]:
        combined = f"{sender} {subject} {text}"

        if self.SHOPEE_PATTERN.search(combined):
            if "shopee vip" in combined.lower():
                return "Shopee VIP", "shopping"
            return "Shopee", "shopping"

        if self.LAZADA_PATTERN.search(combined):
            return "Lazada", "shopping"

        if self.STEAM_PATTERN.search(combined):
            return "Steam", "gaming"

        vps_match = self.VPS_PATTERN.search(combined)
        if vps_match:
            merchant_name = vps_match.group(0).strip().title()
            return merchant_name, "vps"

        if self.MARIBANK_PATTERN.search(combined):
            # Check for specific merchant within MariBank notification
            to_match = re.search(r"(?:paid to|transfer to|sent to|at)\s+([A-Za-z0-9\s\.\-_]+?)(?:\.|\n|\r|,|;|\sfor)", text, re.IGNORECASE)
            if to_match:
                merchant = to_match.group(1).strip()
                return f"MariBank: {merchant}", "banking"
            return "MariBank", "banking"

        # General merchant fallback from subject or sender
        if sender and "@" in sender:
            domain = sender.split("@")[-1].split(".")[0].capitalize()
            return domain, "general"

        return "Unknown Merchant", "general"

    def parse_receipt(
        self,
        email_text: str,
        subject: str = "",
        sender: str = "",
        timestamp: datetime | None = None,
        auto_deduct: bool = True,
    ) -> ReceiptTransaction:
        """Parses an incoming email receipt, validates against GCash blocklist, and deducts from MariBank tracker."""
        self.check_gcash_violation(email_text, subject=subject, sender=sender)

        amount, currency = self.parse_amount_and_currency(f"{subject}\n{email_text}")
        merchant, category = self.extract_merchant_and_category(email_text, subject=subject, sender=sender)

        tx_time = timestamp or self.parse_timestamp(email_text)

        # Extract transaction ID if present
        tx_id_match = re.search(r"(?:ref(?:erence)?\s*(?:no|number|id)?|tx(?:id)?|order\s*id)[:\s#]*([A-Za-z0-9\-_]+)", email_text, re.IGNORECASE)
        tx_id = tx_id_match.group(1) if tx_id_match else ""

        tx = ReceiptTransaction(
            merchant=merchant,
            amount=amount,
            currency=currency,
            timestamp=tx_time,
            category=category,
            raw_subject=subject,
            source="email",
            transaction_id=tx_id,
        )

        if auto_deduct and self.tracker is not None:
            self.tracker.deduct_expense(tx)

        return tx
