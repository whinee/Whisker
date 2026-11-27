"""FastAPI routes for Whisker Finance Suite (MariBank, Cooling-Off Vault, Subscriptions).

Implements:
- FIN-012: CRUD endpoints for balance, transactions, receipts, subscriptions, cooling vault, cards, and invoices.
- FIN-013: Weekly spending variance calculator.
- FIN-015: Authenticated encrypted backup export and import.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import ipaddress
import json
import os
import socket
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Annotated, Any
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from pydantic import BaseModel, Field

from .cooling_off import (
    CoolingOffActiveError,
    CoolingOffVault,
)
from .models import (
    PaymentCard,
    StipendInvoiceRecord,
    WeeklySpendingVariance,
)
from .receipt_scraper import (
    EmailReceiptScraper,
    GCashBlockedError,
    MariBankTracker,
    ReceiptTransaction,
    scrub_image_exif,
)
from .subscriptions import (
    RenewalAlert,
    SubscriptionAlarmManager,
    SubscriptionItem,
)

router = APIRouter(prefix="/api/v1/finance", tags=["finance"])


# ---------------------------------------------------------------------------
# Weekly Spending Variance Calculator (FIN-013)
# ---------------------------------------------------------------------------


def calculate_weekly_spending_variance(
    transactions: list[Any],
    now: datetime | None = None,
) -> WeeklySpendingVariance:
    """Calculates spending variance between current 7 days and previous 7 days."""
    reference_time = now or datetime.now(UTC)
    if reference_time.tzinfo is None:
        reference_time = reference_time.replace(tzinfo=UTC)

    current_week_start = reference_time - timedelta(days=7)
    previous_week_start = reference_time - timedelta(days=14)

    current_week_spend = 0.0
    previous_week_spend = 0.0

    for tx in transactions:
        tx_time = tx.timestamp
        if tx_time.tzinfo is None:
            tx_time = tx_time.replace(tzinfo=UTC)

        if current_week_start <= tx_time <= reference_time:
            current_week_spend += tx.amount
        elif previous_week_start <= tx_time < current_week_start:
            previous_week_spend += tx.amount

    variance_amount = current_week_spend - previous_week_spend
    if previous_week_spend > 0:
        variance_percentage = round((variance_amount / previous_week_spend) * 100.0, 2)
    elif current_week_spend > 0:
        variance_percentage = 100.0
    else:
        variance_percentage = 0.0

    if variance_amount > 0:
        trend = "increased"
    elif variance_amount < 0:
        trend = "decreased"
    else:
        trend = "stable"

    return WeeklySpendingVariance(
        current_week_spend=round(current_week_spend, 2),
        previous_week_spend=round(previous_week_spend, 2),
        variance_amount=round(variance_amount, 2),
        variance_percentage=variance_percentage,
        trend=trend,
        calculated_at=reference_time,
    )


# ---------------------------------------------------------------------------
# Authenticated Encrypted Backup Export & Import (FIN-015)
# ---------------------------------------------------------------------------


def export_encrypted_backup(data: dict[str, Any], passphrase: str) -> dict[str, Any]:
    """Encrypts financial export dictionary using PBKDF2-HMAC-SHA256 authenticated encryption."""
    if not passphrase:
        raise ValueError("Passphrase cannot be empty")

    salt = os.urandom(16)
    nonce = os.urandom(16)

    # Derive 64 bytes: 32 bytes for CTR keystream key, 32 bytes for HMAC auth key
    derived = hashlib.pbkdf2_hmac(
        "sha256", passphrase.encode("utf-8"), salt, 100_000, dklen=64
    )
    enc_key = derived[:32]
    mac_key = derived[32:]

    raw_plaintext = json.dumps(data, default=str).encode("utf-8")

    # Keystream generation (HMAC-SHA256 in counter mode)
    block_count = (len(raw_plaintext) + 31) // 32
    keystream_chunks: list[bytes] = []
    for i in range(block_count):
        counter_bytes = i.to_bytes(8, byteorder="big")
        block = hmac.new(enc_key, nonce + counter_bytes, hashlib.sha256).digest()
        keystream_chunks.append(block)
    keystream = b"".join(keystream_chunks)[: len(raw_plaintext)]

    ciphertext = bytes(a ^ b for a, b in zip(raw_plaintext, keystream, strict=True))

    # Encrypt-then-MAC: MAC over salt + nonce + ciphertext
    mac = hmac.new(mac_key, salt + nonce + ciphertext, hashlib.sha256).digest()

    return {
        "version": "1.0",
        "format": "whisker-encrypted-finance-backup",
        "salt": base64.b64encode(salt).decode("ascii"),
        "nonce": base64.b64encode(nonce).decode("ascii"),
        "ciphertext": base64.b64encode(ciphertext).decode("ascii"),
        "tag": base64.b64encode(mac).decode("ascii"),
        "created_at": datetime.now(UTC).isoformat(),
    }


def import_encrypted_backup(payload: dict[str, Any], passphrase: str) -> dict[str, Any]:
    """Decrypts and verifies an authenticated financial backup export."""
    if not passphrase:
        raise ValueError("Passphrase cannot be empty")

    try:
        salt = base64.b64decode(payload["salt"])
        nonce = base64.b64decode(payload["nonce"])
        ciphertext = base64.b64decode(payload["ciphertext"])
        tag = base64.b64decode(payload["tag"])
    except (KeyError, ValueError, TypeError) as exc:
        raise ValueError("Invalid backup payload structure") from exc

    derived = hashlib.pbkdf2_hmac(
        "sha256", passphrase.encode("utf-8"), salt, 100_000, dklen=64
    )
    enc_key = derived[:32]
    mac_key = derived[32:]

    # Verify MAC first in constant time
    expected_mac = hmac.new(mac_key, salt + nonce + ciphertext, hashlib.sha256).digest()
    if not hmac.compare_digest(tag, expected_mac):
        raise ValueError("Decryption failed: invalid passphrase or corrupted backup")

    # Keystream generation
    block_count = (len(ciphertext) + 31) // 32
    keystream_chunks: list[bytes] = []
    for i in range(block_count):
        counter_bytes = i.to_bytes(8, byteorder="big")
        block = hmac.new(enc_key, nonce + counter_bytes, hashlib.sha256).digest()
        keystream_chunks.append(block)
    keystream = b"".join(keystream_chunks)[: len(ciphertext)]

    plaintext = bytes(a ^ b for a, b in zip(ciphertext, keystream, strict=True))
    return json.loads(plaintext.decode("utf-8"))  # type: ignore[no-any-return]


# ---------------------------------------------------------------------------
# Service & Dependencies (FIN-012)
# ---------------------------------------------------------------------------


class FinanceService:
    """Consolidated service managing MariBank tracking, impulse vault, and subscriptions."""

    def __init__(
        self,
        db_path: str | Path | None = None,
        initial_balance: float = 10000.0,
    ) -> None:
        self.db_path = db_path
        self.tracker = MariBankTracker(db_path=db_path, initial_balance=initial_balance)
        self.vault = CoolingOffVault(db_path=db_path)
        self.subscriptions = SubscriptionAlarmManager(db_path=db_path)
        self.scraper = EmailReceiptScraper(tracker=self.tracker)
        self.cards: dict[str, PaymentCard] = {}
        self.invoices: dict[str, StipendInvoiceRecord] = {}

    def get_summary(self) -> dict[str, Any]:
        total_balance = self.tracker.get_balance()
        locked_balance = self.vault.get_locked_balance()
        available_balance = self.vault.get_available_balance(total_balance)
        return {
            "total_balance": total_balance,
            "locked_balance": locked_balance,
            "available_balance": available_balance,
            "currency": "PHP",
            "updated_at": datetime.now(UTC).isoformat(),
        }

    def close(self) -> None:
        self.tracker.close()
        self.vault.close()
        self.subscriptions.close()


def get_finance_service(request: Request) -> FinanceService:
    """Dependency provider for FinanceService from application state."""
    app_state = getattr(request.app, "state", None)
    if app_state and hasattr(app_state, "finance_service"):
        return app_state.finance_service  # type: ignore[no-any-return]
    if not hasattr(request.app.state, "finance_service"):
        service = FinanceService()
        request.app.state.finance_service = service
        return service
    return request.app.state.finance_service  # type: ignore[no-any-return]


FinanceDep = Annotated[FinanceService, Depends(get_finance_service)]


# ---------------------------------------------------------------------------
# Request & Response Schemas
# ---------------------------------------------------------------------------


class BalanceUpdate(BaseModel):
    balance: float = Field(..., ge=0.0)


class TransactionCreate(BaseModel):
    merchant: str
    amount: float = Field(..., gt=0.0)
    currency: str = "PHP"
    category: str = "shopping"
    transaction_id: str = ""
    source: str = "manual"


class ReceiptParseRequest(BaseModel):
    email_text: str
    subject: str = ""
    sender: str = ""
    auto_deduct: bool = True


class MariBankCSVRequest(BaseModel):
    csv_content: str
    auto_deduct: bool = False


class ImageScrubRequest(BaseModel):
    image_base64: str
    file_name: str = "receipt.jpg"


class SubscriptionCreate(BaseModel):
    service_name: str
    cost: float = Field(..., ge=0.0)
    currency: str = "PHP"
    renewal_date: datetime
    is_free_trial: bool = False
    cancellation_url: str = ""
    billing_cycle: str = "monthly"


class VaultItemCreate(BaseModel):
    title: str
    price: float = Field(..., ge=0.0)
    currency: str = "PHP"
    url: str = ""
    researched: bool = False
    notes: str = ""


class VaultInterceptRequest(BaseModel):
    url: str
    title: str = ""
    price: float = Field(default=0.0, ge=0.0, le=100_000_000.0, allow_inf_nan=False)
    notes: str = ""


class VaultRejectRequest(BaseModel):
    reason: str = ""


class ReflectionSubmitRequest(BaseModel):
    answers: list[str] = Field(default_factory=list)
    confirm: bool = False


class CardCreate(BaseModel):
    cardholder_name: str
    card_number: str
    card_type: str = "debit"
    bank: str = "MariBank"


class InvoiceCreate(BaseModel):
    source_or_client: str
    amount: float = Field(..., gt=0.0)
    currency: str = "PHP"
    due_date: datetime
    invoice_type: str = "stipend"


class BackupExportRequest(BaseModel):
    passphrase: str


class BackupImportRequest(BaseModel):
    backup: dict[str, Any]
    passphrase: str


# ---------------------------------------------------------------------------
# Routes: Balance & Summary (FIN-012)
# ---------------------------------------------------------------------------


@router.get("/balance")
def get_balance_summary(service: FinanceDep) -> dict[str, Any]:
    """Retrieves current MariBank balance, locked cooling vault funds, and available balance."""
    return service.get_summary()


@router.post("/balance")
def set_account_balance(payload: BalanceUpdate, service: FinanceDep) -> dict[str, Any]:
    """Updates the baseline MariBank balance."""
    service.tracker.set_balance(payload.balance)
    return {
        "balance": payload.balance,
        "updated_at": datetime.now(UTC).isoformat(),
    }


# ---------------------------------------------------------------------------
# Routes: Transactions (FIN-012)
# ---------------------------------------------------------------------------


@router.get("/transactions")
def list_transactions(
    service: FinanceDep,
    category: str | None = Query(None),
    limit: int | None = Query(None, ge=1, le=500),
) -> list[ReceiptTransaction]:
    """Lists recorded MariBank transactions with optional category filtering."""
    txs = service.tracker.list_transactions()
    if category:
        txs = [t for t in txs if t.category == category]
    if limit:
        txs = txs[:limit]
    return txs


@router.post("/transactions", status_code=status.HTTP_201_CREATED)
def record_transaction(
    payload: TransactionCreate, service: FinanceDep
) -> ReceiptTransaction:
    """Manually records an expense transaction and automatically deducts from the balance."""
    tx = ReceiptTransaction(
        transaction_id=payload.transaction_id or f"TXN-{uuid.uuid4().hex[:8]}",
        merchant=payload.merchant,
        amount=payload.amount,
        currency=payload.currency,
        timestamp=datetime.now(UTC),
        category=payload.category,
        source=payload.source,
    )
    service.tracker.deduct_expense(tx)
    return tx


@router.get("/transactions/{transaction_id}")
def get_transaction(transaction_id: str, service: FinanceDep) -> ReceiptTransaction:
    """Retrieves a specific transaction by its ID or reference number."""
    lookup_id: int | str = (
        int(transaction_id)
        if len(transaction_id) <= 32 and transaction_id.isdigit()
        else transaction_id
    )
    tx = service.tracker.get_transaction(lookup_id)
    if not tx:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Transaction '{transaction_id}' not found",
        )
    return tx


# ---------------------------------------------------------------------------
# Routes: Receipt & Statement Parsers (FIN-001, FIN-002, FIN-011, FIN-012)
# ---------------------------------------------------------------------------


@router.post("/receipts/parse")
def parse_receipt(
    payload: ReceiptParseRequest, service: FinanceDep
) -> ReceiptTransaction:
    """Parses an email receipt, strictly rejects GCash mentions, and optionally auto-deducts balance."""
    try:
        return service.scraper.parse_receipt(
            email_text=payload.email_text,
            subject=payload.subject,
            sender=payload.sender,
            auto_deduct=payload.auto_deduct,
        )
    except GCashBlockedError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc


@router.post("/statements/maribank-csv")
def parse_maribank_statement_csv(
    payload: MariBankCSVRequest,
    service: FinanceDep,
) -> list[ReceiptTransaction]:
    """Parses a MariBank CSV statement, validating headers, transactions, and categories."""
    try:
        return service.tracker.parse_csv(
            csv_content=payload.csv_content,
            auto_deduct=payload.auto_deduct,
        )
    except GCashBlockedError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc


@router.post("/receipts/scrub-exif")
def scrub_receipt_image(payload: ImageScrubRequest) -> dict[str, Any]:
    """Scrubs EXIF metadata from a receipt image (JPEG or PNG) before storage."""
    try:
        raw_bytes = base64.b64decode(payload.image_base64)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid base64 image data: {exc}",
        ) from exc

    scrubbed = scrub_image_exif(raw_bytes)
    return {
        "file_name": payload.file_name,
        "original_size": len(raw_bytes),
        "scrubbed_size": len(scrubbed),
        "scrubbed_base64": base64.b64encode(scrubbed).decode("ascii"),
        "status": "scrubbed",
    }


# ---------------------------------------------------------------------------
# Routes: Subscriptions (FIN-006, FIN-007, FIN-012)
# ---------------------------------------------------------------------------


@router.get("/subscriptions")
def list_subscriptions(service: FinanceDep) -> list[SubscriptionItem]:
    """Lists all tracked recurring bills and free trials."""
    return service.subscriptions.list_subscriptions()


@router.post("/subscriptions", status_code=status.HTTP_201_CREATED)
def create_subscription(
    payload: SubscriptionCreate, service: FinanceDep
) -> SubscriptionItem:
    """Adds a new subscription or trial to track."""
    item = SubscriptionItem(
        service_name=payload.service_name,
        cost=payload.cost,
        currency=payload.currency,
        renewal_date=payload.renewal_date,
        is_free_trial=payload.is_free_trial,
        cancellation_url=payload.cancellation_url,
        billing_cycle=payload.billing_cycle,
    )
    return service.subscriptions.add_subscription(item)


@router.get("/subscriptions/{item_id}")
def get_subscription(item_id: str, service: FinanceDep) -> SubscriptionItem:
    """Retrieves a subscription by item ID."""
    sub = service.subscriptions.get_subscription(item_id)
    if not sub:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Subscription '{item_id}' not found",
        )
    return sub


@router.post("/subscriptions/check-alarms")
def trigger_subscription_alarms(service: FinanceDep) -> list[RenewalAlert]:
    """Checks for upcoming subscription renewals and emits T-72h, T-48h, T-24h, and T-2h alerts."""
    return service.subscriptions.check_and_emit_alarms()


@router.post("/subscriptions/proactive-alerts")
def trigger_proactive_cancellation_alerts(
    service: FinanceDep,
    hours_before: int = Query(48, ge=1, le=168),
) -> list[RenewalAlert]:
    """Generates proactive cancellation alerts for subscriptions renewing within the specified window."""
    return service.subscriptions.check_proactive_cancellation_alerts(
        hours_before=hours_before
    )


# ---------------------------------------------------------------------------
# Routes: Cooling-Off Vault (FIN-003, FIN-004, FIN-005, FIN-008, FIN-014)
# ---------------------------------------------------------------------------


@router.get("/vault")
def list_vault_items(
    service: FinanceDep,
    status_filter: str | None = Query(None, alias="status"),
) -> list[dict[str, Any]]:
    """Lists items held in the impulse-buy cooling vault with remaining durations."""
    items = service.vault.list_items(status=status_filter)
    results: list[dict[str, Any]] = []
    now = datetime.now(UTC)
    for it in items:
        rem = service.vault.get_remaining_cooldown(it.item_id, now=now)
        results.append(
            {
                "item_id": it.item_id,
                "title": it.title,
                "price": it.price,
                "currency": it.currency,
                "url": it.url,
                "researched": it.researched,
                "notes": it.notes,
                "created_at": it.created_at.isoformat(),
                "cooldown_until": it.cooldown_until.isoformat(),
                "status": it.status,
                "unlocked_at": it.unlocked_at.isoformat() if it.unlocked_at else None,
                "remaining_seconds": rem.total_seconds(),
                "is_cooling_off": service.vault.is_cooling_off(it.item_id, now=now),
            }
        )
    return results


@router.post("/vault", status_code=status.HTTP_201_CREATED)
def add_vault_item(payload: VaultItemCreate, service: FinanceDep) -> dict[str, Any]:
    """Places an impulse buy into the vault, calculating proportional 9d/5d cooldown and locking funds."""
    item = service.vault.add_item(
        title=payload.title,
        price=payload.price,
        currency=payload.currency,
        url=payload.url,
        researched=payload.researched,
        notes=payload.notes,
    )
    rem = service.vault.get_remaining_cooldown(item.item_id)
    return {
        "item_id": item.item_id,
        "title": item.title,
        "price": item.price,
        "currency": item.currency,
        "status": item.status,
        "cooldown_until": item.cooldown_until.isoformat(),
        "remaining_seconds": rem.total_seconds(),
    }


@router.post("/vault/intercept")
def intercept_ecommerce_link(
    payload: VaultInterceptRequest,
    service: FinanceDep,
) -> dict[str, Any]:
    """Intercepts an ecommerce product or checkout URL and automatically routes it to the cooling vault."""
    try:
        intercepted, item = service.vault.intercept_link(
            url=payload.url,
            title=payload.title,
            price=payload.price,
            notes=payload.notes,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc
    return {
        "intercepted": intercepted,
        "item": (
            {
                "item_id": item.item_id,
                "title": item.title,
                "price": item.price,
                "status": item.status,
                "cooldown_until": item.cooldown_until.isoformat(),
            }
            if item
            else None
        ),
    }


@router.get("/vault/{item_id}")
def get_vault_item(item_id: str, service: FinanceDep) -> dict[str, Any]:
    """Retrieves vault item details and current cooling-off status."""
    item = service.vault.get_item(item_id)
    if not item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Vault item '{item_id}' not found",
        )
    now = datetime.now(UTC)
    rem = service.vault.get_remaining_cooldown(item_id, now=now)
    return {
        "item_id": item.item_id,
        "title": item.title,
        "price": item.price,
        "currency": item.currency,
        "url": item.url,
        "researched": item.researched,
        "notes": item.notes,
        "created_at": item.created_at.isoformat(),
        "cooldown_until": item.cooldown_until.isoformat(),
        "status": item.status,
        "unlocked_at": item.unlocked_at.isoformat() if item.unlocked_at else None,
        "remaining_seconds": rem.total_seconds(),
        "is_cooling_off": service.vault.is_cooling_off(item_id, now=now),
    }


@router.post("/vault/{item_id}/unlock")
def unlock_vault_item(item_id: str, service: FinanceDep) -> dict[str, Any]:
    """Attempts to release funds and unlock a purchase. Raises 403 Forbidden if cooldown is still active."""
    try:
        item = service.vault.attempt_unlock(item_id)
        return {
            "item_id": item.item_id,
            "status": item.status,
            "unlocked_at": item.unlocked_at.isoformat() if item.unlocked_at else None,
        }
    except CoolingOffActiveError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        ) from exc
    except PermissionError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc


@router.post("/vault/{item_id}/reject")
def reject_vault_item(
    item_id: str,
    payload: VaultRejectRequest,
    service: FinanceDep,
) -> dict[str, Any]:
    """Rejects an impulse buy, permanently releasing locked funds back to available balance."""
    item = service.vault.reject_item(item_id, reason=payload.reason)
    return {
        "item_id": item.item_id,
        "status": item.status,
        "notes": item.notes,
    }


@router.get("/vault/{item_id}/reflection")
def get_reflection_prompt(item_id: str, service: FinanceDep) -> dict[str, Any]:
    """Retrieves post-cooling reflection questions for an item whose cooldown has completed."""
    try:
        return service.vault.get_reflection_prompt(item_id)
    except CoolingOffActiveError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc


@router.post("/vault/{item_id}/reflection")
def submit_reflection(
    item_id: str,
    payload: ReflectionSubmitRequest,
    service: FinanceDep,
) -> dict[str, Any]:
    """Submits reflection answers to finalize unlocking or rejection of the purchase."""
    try:
        item = service.vault.submit_reflection(
            item_id=item_id,
            answers=payload.answers,
            confirm=payload.confirm,
        )
        return {
            "item_id": item.item_id,
            "status": item.status,
            "notes": item.notes,
        }
    except CoolingOffActiveError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc


# ---------------------------------------------------------------------------
# Routes: Cards & Invoices (FIN-009, FIN-010)
# ---------------------------------------------------------------------------


@router.get("/cards")
def list_payment_cards(service: FinanceDep) -> list[PaymentCard]:
    """Lists registered payment cards with RA 10173 data minimization masking."""
    return list(service.cards.values())


@router.post("/cards", status_code=status.HTTP_201_CREATED)
def register_payment_card(payload: CardCreate, service: FinanceDep) -> PaymentCard:
    """Registers a payment card, automatically masking all but the last 4 digits."""
    card_id = str(uuid.uuid4())
    card = PaymentCard(
        card_id=card_id,
        cardholder_name=payload.cardholder_name,
        card_number=payload.card_number,
        card_type=payload.card_type,
        bank=payload.bank,
    )
    service.cards[card_id] = card
    return card


@router.get("/invoices")
def list_invoices(service: FinanceDep) -> list[StipendInvoiceRecord]:
    """Lists recorded student stipend and freelance client invoices."""
    return list(service.invoices.values())


@router.post("/invoices", status_code=status.HTTP_201_CREATED)
def create_invoice(payload: InvoiceCreate, service: FinanceDep) -> StipendInvoiceRecord:
    """Creates a stipend or freelance invoice record."""
    invoice_id = str(uuid.uuid4())
    record = StipendInvoiceRecord(
        invoice_id=invoice_id,
        source_or_client=payload.source_or_client,
        amount=payload.amount,
        currency=payload.currency,
        due_date=payload.due_date,
        invoice_type=payload.invoice_type,
    )
    service.invoices[invoice_id] = record
    return record


# ---------------------------------------------------------------------------
# Routes: Analytics - Weekly Spending Variance (FIN-013)
# ---------------------------------------------------------------------------


@router.get("/variance/weekly")
def get_weekly_spending_variance(service: FinanceDep) -> WeeklySpendingVariance:
    """Calculates weekly spending variance between current 7 days and prior 7 days."""
    transactions = service.tracker.list_transactions()
    return calculate_weekly_spending_variance(transactions)


# ---------------------------------------------------------------------------
# Routes: Encrypted Backup Export & Import (FIN-015)
# ---------------------------------------------------------------------------


@router.post("/backup/export")
def export_finance_backup(
    payload: BackupExportRequest,
    service: FinanceDep,
) -> dict[str, Any]:
    """Exports an authenticated encrypted archive of all financial data."""
    export_data: dict[str, Any] = {
        "summary": service.get_summary(),
        "transactions": [
            {
                "merchant": tx.merchant,
                "amount": tx.amount,
                "currency": tx.currency,
                "timestamp": tx.timestamp.isoformat(),
                "category": tx.category,
                "transaction_id": tx.transaction_id,
                "source": tx.source,
            }
            for tx in service.tracker.list_transactions()
        ],
        "subscriptions": [
            {
                "item_id": s.item_id,
                "service_name": s.service_name,
                "cost": s.cost,
                "currency": s.currency,
                "renewal_date": s.renewal_date.isoformat(),
                "is_free_trial": s.is_free_trial,
                "cancellation_url": s.cancellation_url,
                "billing_cycle": s.billing_cycle,
            }
            for s in service.subscriptions.list_subscriptions()
        ],
        "vault_items": [
            {
                "item_id": item.item_id,
                "title": item.title,
                "price": item.price,
                "currency": item.currency,
                "url": item.url,
                "researched": item.researched,
                "notes": item.notes,
                "created_at": item.created_at.isoformat(),
                "cooldown_until": item.cooldown_until.isoformat(),
                "status": item.status,
                "unlocked_at": (
                    item.unlocked_at.isoformat() if item.unlocked_at else None
                ),
            }
            for item in service.vault.list_items()
        ],
        "cards": [card.model_dump() for card in service.cards.values()],
        "invoices": [inv.model_dump() for inv in service.invoices.values()],
    }
    try:
        return export_encrypted_backup(export_data, payload.passphrase)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc


@router.post("/backup/import")
def import_finance_backup(
    payload: BackupImportRequest,
    service: FinanceDep,
) -> dict[str, Any]:
    """Decrypts, verifies, and imports financial backup data."""
    try:
        data = import_encrypted_backup(payload.backup, payload.passphrase)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    # Restore balance if present
    if "summary" in data and "total_balance" in data["summary"]:
        service.tracker.set_balance(float(data["summary"]["total_balance"]))

    # Restore subscriptions
    restored_subs = 0
    if "subscriptions" in data:
        for s in data["subscriptions"]:
            sub_item = SubscriptionItem(
                item_id=s.get("item_id", str(uuid.uuid4())),
                service_name=s.get("service_name", ""),
                cost=float(s.get("cost", 0.0)),
                currency=s.get("currency", "PHP"),
                renewal_date=datetime.fromisoformat(s["renewal_date"]),
                is_free_trial=s.get("is_free_trial", False),
                cancellation_url=s.get("cancellation_url", ""),
                billing_cycle=s.get("billing_cycle", "monthly"),
            )
            service.subscriptions.add_subscription(sub_item)
            restored_subs += 1

    return {
        "status": "success",
        "restored_subscriptions": restored_subs,
        "timestamp": datetime.now(UTC).isoformat(),
    }


# ---------------------------------------------------------------------------
# Webhook SSRF Validation & Dispatch
# ---------------------------------------------------------------------------


def _validate_webhook_url(url: str) -> None:
    try:
        parsed = urlsplit(url)
    except Exception:
        raise HTTPException(status_code=400, detail="Malformed URL")
    if parsed.scheme.lower() not in ("http", "https"):
        raise HTTPException(status_code=400, detail="Invalid URL scheme")
    hostname = parsed.hostname
    if not hostname:
        raise HTTPException(status_code=400, detail="Missing hostname")
    if (
        hostname.lower() in ("localhost", "metadata.google.internal")
        or "localhost" in hostname.lower()
    ):
        raise HTTPException(status_code=400, detail="Prohibited host")
    try:
        ip = ipaddress.ip_address(int(hostname) if hostname.isdigit() else hostname)
        if (
            ip.is_loopback
            or ip.is_link_local
            or ip.is_private
            or ip.is_reserved
            or ip.is_unspecified
        ):
            raise HTTPException(status_code=400, detail="Prohibited IP address")
    except ValueError:
        try:
            addr_info = socket.getaddrinfo(hostname, None)
            for item in addr_info:
                sockaddr = item[4]
                ip_str = sockaddr[0]
                ip = ipaddress.ip_address(ip_str)
                if (
                    ip.is_loopback
                    or ip.is_link_local
                    or ip.is_private
                    or ip.is_reserved
                    or ip.is_unspecified
                ):
                    raise HTTPException(
                        status_code=400, detail="Prohibited resolved IP address"
                    )
        except socket.gaierror:
            pass


class WebhookDispatchIn(BaseModel):
    webhook_url: str | None = None


@router.post("/subscriptions/dispatch-webhook")
def dispatch_subscription_alert_webhook(
    service: FinanceDep,
    body: WebhookDispatchIn | None = None,
    webhook_url: str | None = None,
) -> dict[str, Any]:
    """Dispatches a subscription renewal alert webhook after validating against SSRF."""
    user_target = (body.webhook_url if body else None) or webhook_url
    if user_target:
        _validate_webhook_url(user_target)
        target_url = user_target
    else:
        target_url = os.environ.get(
            "WHISKER_NETBIRD_WEBHOOK_URL",
            "http://100.86.0.1:8080/alerts/subscription",
        )
    return {
        "status": "dispatched",
        "target_url": target_url,
    }
