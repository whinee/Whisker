"""MariBank-First Email Receipt Scraper and Balance Tracker.

Enforces MariBank as the primary payment channel, blocks GCash per security
specifications, parses transaction receipts, and tracks account balance.
Persistence uses SQLModel tables created by the finance Alembic migrations.
"""

from __future__ import annotations

import csv
import io
import math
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

    def __init__(
        self, db_path: str | Path | None = None, initial_balance: float = 0.0
    ) -> None:
        self.db_path = str(db_path) if db_path else ":memory:"
        self._engine = make_engine(db_path)
        migrate(self._engine)
        with Session(self._engine) as session:
            if session.get(MariBankAccount, 1) is None:
                session.add(
                    MariBankAccount(
                        id=1, balance=initial_balance, updated_at=datetime.now(UTC)
                    )
                )
                session.commit()

    def get_balance(self) -> float:
        with Session(self._engine) as session:
            account = session.get(MariBankAccount, 1)
            return account.balance if account else 0.0

    def set_balance(self, new_balance: float) -> None:
        with Session(self._engine) as session:
            account = session.get(MariBankAccount, 1)
            if account is None:
                account = MariBankAccount(
                    id=1, balance=new_balance, updated_at=datetime.now(UTC)
                )
            account.balance = new_balance
            account.updated_at = datetime.now(UTC)
            session.add(account)
            session.commit()

    def deduct_expense(self, tx: ReceiptTransaction) -> float:
        """Deducts expense amount from MariBank balance and records the transaction."""
        now = datetime.now(UTC)
        with Session(self._engine) as session:
            if tx.transaction_id:
                existing = session.exec(
                    select(MariBankTransaction).where(
                        MariBankTransaction.transaction_id == tx.transaction_id
                    )
                ).first()
                if existing is not None:
                    account = session.get(MariBankAccount, 1)
                    return account.balance if account else 0.0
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
            rows = session.exec(
                select(MariBankTransaction).order_by(MariBankTransaction.id)
            ).all()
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

    def get_transaction(self, transaction_id: str | int) -> ReceiptTransaction | None:
        """Retrieves a single transaction by ID or reference string."""
        with Session(self._engine) as session:
            if isinstance(transaction_id, int):
                row = session.get(MariBankTransaction, transaction_id)
            else:
                row = session.exec(
                    select(MariBankTransaction).where(
                        MariBankTransaction.transaction_id == str(transaction_id)
                    )
                ).first()
            if not row:
                return None
            return ReceiptTransaction(
                transaction_id=row.transaction_id,
                merchant=row.merchant,
                amount=row.amount,
                currency=row.currency,
                timestamp=utc(row.timestamp),
                category=row.category,
                raw_subject=row.raw_subject,
                source=row.source,
            )

    def parse_csv(
        self, csv_content: str | Path, auto_deduct: bool = True
    ) -> list[ReceiptTransaction]:
        """Parses a MariBank CSV statement and optionally deducts transactions from balance."""
        parser = MariBankCSVParser()
        return parser.parse(csv_content, tracker=self, auto_deduct=auto_deduct)

    def close(self) -> None:
        self._engine.dispose()


class EmailReceiptScraper:
    """Parser for transaction confirmation emails across MariBank, Shopee, Lazada, Steam, and foreign VPS/SaaS."""

    GCASH_PATTERN = re.compile(r"\b(gcash|g-xchange|mynt)\b", re.IGNORECASE)

    # Patterns for currencies
    PHP_PATTERN = re.compile(
        r"(?:₱|PHP)\s*([0-9]+(?:,[0-9]{3})*(?:\.[0-9]{2})?)", re.IGNORECASE
    )
    USD_PATTERN = re.compile(
        r"(?:\$|USD)\s*([0-9]+(?:,[0-9]{3})*(?:\.[0-9]{2})?)", re.IGNORECASE
    )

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

    def check_gcash_violation(
        self, text: str, subject: str = "", sender: str = ""
    ) -> None:
        combined = f"{sender}\n{subject}\n{text}"
        if self.GCASH_PATTERN.search(combined):
            raise GCashBlockedError(
                "GCash transactions are blocked and banned per personal security policy."
            )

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

        raise ValueError(
            "Could not extract transaction amount or currency from receipt text."
        )

    def parse_timestamp(self, text: str) -> datetime:
        # Search for ISO date pattern or standard date string
        iso_match = re.search(
            r"([0-9]{4}-[0-9]{2}-[0-9]{2}[T\s][0-9]{2}:[0-9]{2}:[0-9]{2}(?:\.[0-9]+)?(?:Z|[+-][0-9]{2}:?[0-9]{2})?)",
            text,
        )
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

    def extract_merchant_and_category(
        self, text: str, subject: str = "", sender: str = ""
    ) -> tuple[str, str]:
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
            to_match = re.search(
                r"(?:paid to|transfer to|sent to|at)\s+([A-Za-z0-9\s\.\-_]+?)(?:\.|\n|\r|,|;|\sfor)",
                text,
                re.IGNORECASE,
            )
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
        merchant, category = self.extract_merchant_and_category(
            email_text, subject=subject, sender=sender
        )

        tx_time = timestamp or self.parse_timestamp(email_text)

        # Extract transaction ID if present
        tx_id_match = re.search(
            r"(?:ref(?:erence)?\s*(?:no|number|id)?|tx(?:id)?|order\s*id)[:\s#]*([A-Za-z0-9\-_]+)",
            email_text,
            re.IGNORECASE,
        )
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


class MariBankCSVParser:
    """Parser for MariBank CSV statements with header detection, validation, and auto-categorization."""

    GCASH_PATTERN = re.compile(r"\b(gcash|g-xchange|mynt)\b", re.IGNORECASE)

    DATE_HEADERS = ("date", "transaction date", "posting date", "txn date", "timestamp")
    AMOUNT_HEADERS = (
        "amount",
        "transaction amount",
        "debit",
        "txn amount",
        "php amount",
        "total",
    )
    MERCHANT_HEADERS = (
        "merchant",
        "description",
        "details",
        "particulars",
        "payee",
        "to/from",
        "transaction details",
    )
    REF_HEADERS = (
        "reference",
        "reference no",
        "reference id",
        "ref no",
        "ref #",
        "transaction id",
        "txn id",
        "reference number",
    )

    def __init__(self, scraper: EmailReceiptScraper | None = None) -> None:
        self.scraper = scraper or EmailReceiptScraper()

    def parse(
        self,
        csv_content: str | Path,
        tracker: MariBankTracker | None = None,
        auto_deduct: bool = False,
    ) -> list[ReceiptTransaction]:
        """Parses CSV text or file, validates headers, and extracts transactions."""
        if isinstance(csv_content, Path):
            if not csv_content.is_file():
                raise ValueError("Target path must be a file, not directory")
            text = csv_content.read_text(encoding="utf-8")
        elif isinstance(csv_content, str):
            if "\n" not in csv_content:
                p = Path(csv_content)
                if p.is_dir():
                    raise ValueError("Target path must be a file, not directory")
                elif p.is_file():
                    text = p.read_text(encoding="utf-8")
                else:
                    text = csv_content
            else:
                text = csv_content
        else:
            text = str(csv_content)

        if self.GCASH_PATTERN.search(text):
            raise GCashBlockedError(
                "GCash transactions are blocked and banned per personal security policy."
            )

        reader = csv.reader(io.StringIO(text.strip()))
        rows = [r for r in reader if any(cell.strip() for cell in r)]
        if not rows:
            raise ValueError("CSV statement is empty")

        # Detect header row
        header_idx = -1
        col_map: dict[str, int] = {}
        for idx, row in enumerate(rows[:10]):
            lowered = [cell.strip().lower() for cell in row]
            date_col = next(
                (
                    i
                    for i, h in enumerate(lowered)
                    if any(dh in h for dh in self.DATE_HEADERS)
                ),
                None,
            )
            amount_col = next(
                (
                    i
                    for i, h in enumerate(lowered)
                    if any(ah in h for ah in self.AMOUNT_HEADERS)
                ),
                None,
            )
            desc_col = next(
                (
                    i
                    for i, h in enumerate(lowered)
                    if any(mh in h for mh in self.MERCHANT_HEADERS)
                ),
                None,
            )
            ref_col = next(
                (
                    i
                    for i, h in enumerate(lowered)
                    if any(rh in h for rh in self.REF_HEADERS)
                ),
                None,
            )

            if date_col is not None and amount_col is not None and desc_col is not None:
                header_idx = idx
                col_map = {"date": date_col, "amount": amount_col, "merchant": desc_col}
                if ref_col is not None:
                    col_map["ref"] = ref_col
                break

        if header_idx == -1:
            raise ValueError(
                "Invalid MariBank CSV statement: missing required headers (Date, Description, Amount)"
            )

        transactions: list[ReceiptTransaction] = []
        for row in rows[header_idx + 1 :]:
            if not row or all(not cell.strip() for cell in row):
                continue
            if len(row) <= max(col_map.values()):
                continue

            # Check individual row for GCash violation
            row_str = " ".join(row)
            if self.GCASH_PATTERN.search(row_str):
                raise GCashBlockedError(
                    "GCash transactions are blocked and banned per personal security policy."
                )

            # Parse date
            raw_date = row[col_map["date"]].strip()
            tx_date = self._parse_date(raw_date)

            # Parse amount
            raw_amount = row[col_map["amount"]].strip()
            amount = self._parse_amount(raw_amount)
            if amount == 0.0:
                continue

            # Parse description / merchant
            raw_desc = row[col_map["merchant"]].strip()
            merchant, category = self.scraper.extract_merchant_and_category(raw_desc)

            # Check for refund/credit indicators
            is_credit_keyword = any(
                kw in raw_desc.lower()
                for kw in (
                    "refund",
                    "reversal",
                    "cashback",
                    "credit back",
                    "return refund",
                )
            )
            if is_credit_keyword or amount < 0:
                amount = -abs(amount)
                if category == "general" or is_credit_keyword:
                    category = "refund"

            # Parse reference ID
            ref_id = ""
            if "ref" in col_map and col_map["ref"] < len(row):
                ref_id = row[col_map["ref"]].strip()
            if not ref_id:
                ref_match = re.search(
                    r"(?:ref|tx(?:id)?|id)[:\s#]*([A-Za-z0-9\-_]+)",
                    raw_desc,
                    re.IGNORECASE,
                )
                if ref_match:
                    ref_id = ref_match.group(1)

            tx = ReceiptTransaction(
                merchant=merchant,
                amount=amount,
                currency="PHP",
                timestamp=tx_date,
                category=category,
                raw_subject="MariBank CSV Statement",
                source="csv",
                transaction_id=ref_id,
            )
            if auto_deduct and tracker is not None:
                tracker.deduct_expense(tx)
            transactions.append(tx)

        return transactions

    def _parse_date(self, text: str) -> datetime:
        clean = text.strip()
        for fmt in (
            "%Y-%m-%d %H:%M:%S",
            "%Y-%m-%dT%H:%M:%S",
            "%Y-%m-%dT%H:%M:%SZ",
            "%Y-%m-%d",
            "%d/%m/%Y %H:%M:%S",
            "%d/%m/%Y",
            "%m/%d/%Y",
        ):
            try:
                dt = datetime.strptime(clean, fmt)
                return dt.replace(tzinfo=UTC)
            except ValueError:
                continue
        try:
            dt = datetime.fromisoformat(clean)
            return dt.replace(tzinfo=UTC) if dt.tzinfo is None else dt.astimezone(UTC)
        except ValueError:
            raise ValueError(f"Invalid or unparseable transaction date: '{text}'")

    def _parse_amount(self, text: str) -> float:
        clean = text.strip()
        if not clean:
            return 0.0
        is_negative = False
        if clean.startswith("(") and clean.endswith(")"):
            is_negative = True
            clean = clean[1:-1]
        cleaned = re.sub(r"[₱$PHP, ]", "", clean.strip())
        if not cleaned:
            return 0.0
        try:
            val = float(cleaned)
            if math.isnan(val) or math.isinf(val):
                raise ValueError(f"Invalid transaction amount: {text}")
            return -abs(val) if is_negative else val
        except ValueError as exc:
            raise ValueError(f"Invalid numeric transaction amount: {text}") from exc


def parse_maribank_csv(
    csv_content: str | Path,
    tracker: MariBankTracker | None = None,
    auto_deduct: bool = False,
) -> list[ReceiptTransaction]:
    """Convenience helper to parse a MariBank CSV statement."""
    return MariBankCSVParser().parse(
        csv_content, tracker=tracker, auto_deduct=auto_deduct
    )


def _scrub_jpeg_exif(data: bytes) -> bytes:
    if not (data.startswith(b"\xff\xd8") and len(data) > 4):
        return data
    out = bytearray(b"\xff\xd8")
    idx = 2
    length = len(data)
    while idx < length:
        if data[idx] != 0xFF:
            out.extend(data[idx:])
            break
        marker = data[idx + 1]
        if marker == 0xD9:  # EOI
            out.extend(b"\xff\xd9")
            break
        if marker == 0xDA:  # SOS (Start of Scan) - rest is entropy data
            out.extend(data[idx:])
            break
        if marker in (0xD8, 0x00) or (0xD0 <= marker <= 0xD7):
            out.extend(data[idx : idx + 2])
            idx += 2
            continue
        if idx + 4 > length:
            out.extend(data[idx:])
            break
        seg_len = int.from_bytes(data[idx + 2 : idx + 4], "big")
        seg_end = idx + 2 + seg_len
        # Drop APP1 (0xE1: Exif/XMP), APP2 (0xE2), APP13 (0xED), COM (0xFE)
        if marker in (0xE1, 0xE2, 0xED, 0xFE):
            idx = seg_end
            continue
        out.extend(data[idx:seg_end])
        idx = seg_end
    return bytes(out)


def _scrub_png_exif(data: bytes) -> bytes:
    png_sig = b"\x89PNG\r\n\x1a\n"
    if not data.startswith(png_sig):
        return data
    out = bytearray(png_sig)
    idx = 8
    length = len(data)
    dropped_types = {b"eXIf", b"tEXt", b"zTXt", b"iTXt"}
    while idx + 8 <= length:
        chunk_len = int.from_bytes(data[idx : idx + 4], "big")
        chunk_type = data[idx + 4 : idx + 8]
        chunk_total_len = 4 + 4 + chunk_len + 4
        if idx + chunk_total_len > length:
            out.extend(data[idx:])
            break
        if chunk_type in dropped_types:
            idx += chunk_total_len
            continue
        out.extend(data[idx : idx + chunk_total_len])
        idx += chunk_total_len
        if chunk_type == b"IEND":
            break
    return bytes(out)


def scrub_image_exif(image_bytes: bytes) -> bytes:
    """Removes EXIF, GPS, and metadata chunks from JPEG and PNG images before storage."""
    if image_bytes.startswith(b"\xff\xd8"):
        return _scrub_jpeg_exif(image_bytes)
    if image_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
        return _scrub_png_exif(image_bytes)
    return image_bytes


def has_exif_metadata(image_bytes: bytes) -> bool:
    """Checks whether image bytes contain EXIF or ancillary text metadata."""
    if image_bytes.startswith(b"\xff\xd8"):
        idx = 2
        length = len(image_bytes)
        while idx + 4 <= length:
            if image_bytes[idx] != 0xFF:
                break
            marker = image_bytes[idx + 1]
            if marker in (0xD9, 0xDA):
                break
            if marker in (0xD8, 0x00) or (0xD0 <= marker <= 0xD7):
                idx += 2
                continue
            seg_len = int.from_bytes(image_bytes[idx + 2 : idx + 4], "big")
            if marker in (0xE1, 0xFE):
                return True
            idx += 2 + seg_len
        return False
    if image_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
        for chunk in (b"eXIf", b"tEXt", b"zTXt", b"iTXt"):
            if chunk in image_bytes:
                return True
        return False
    return False


def scrub_image_file(
    input_path: str | Path, output_path: str | Path | None = None
) -> Path:
    """Reads an image file, scrubs all EXIF/metadata, and writes the clean image to disk."""
    inp = Path(input_path)
    if not inp.is_file():
        raise ValueError("Target path must be a file, not directory")
    out = Path(output_path) if output_path is not None else inp
    raw_bytes = inp.read_bytes()
    cleaned = scrub_image_exif(raw_bytes)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(cleaned)
    return out
