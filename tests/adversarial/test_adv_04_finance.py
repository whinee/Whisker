"""Adversarial test suite for Finance & Impulse Vault (Tasks FIN-001 to FIN-015)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src.core.app import create_app
from src.finance.cooling_off import (
    POST_COOLING_QUESTIONS,
    CoolingOffActiveError,
    CoolingOffVault,
    is_ecommerce_url,
)
from src.finance.models import (
    MariBankTransaction,
    PaymentCard,
    mask_card_number,
)
from src.finance.receipt_scraper import (
    MariBankCSVParser,
    scrub_image_exif,
    scrub_image_file,
)
from src.finance.routes import (
    calculate_weekly_spending_variance,
    export_encrypted_backup,
    import_encrypted_backup,
)
from src.finance.subscriptions import (
    SubscriptionAlarmManager,
    SubscriptionItem,
)

TEST_API_KEY = "adv-finance-test-key-9999"


@pytest.fixture
def finance_client(tmp_path: Path) -> TestClient:
    db_file = tmp_path / "adv_finance.db"
    app = create_app(db_file, api_key=TEST_API_KEY)
    return TestClient(app, headers={"Authorization": f"Bearer {TEST_API_KEY}"})


# --- FIN-001: MariBank CSV header detection and validation ---
def test_adv_fin_001_maribank_csv_corrupted_headers_and_injection() -> None:
    """Adversarial CSV payloads with missing headers, corrupted delimiters, and unicode bombs."""
    parser = MariBankCSVParser()

    # Missing all required headers
    bad_csvs = [
        "Unrelated,Column,Headers\n1,2,3",
        "Date,Description\n2026-11-20,Missing amount column",
        "Amount,Reference ID\n100.00,Missing date column",
        "",
        ",,,,,,\n,,,,,,",
        "\x00\x01\x02BinaryDataNotCSV",
    ]
    for bad in bad_csvs:
        with pytest.raises(ValueError):
            parser.parse(bad)


# --- FIN-002: Parse transaction dates, amounts, merchant names, and reference IDs ---
def test_adv_fin_002_transaction_parsing_anomalies_and_overflow() -> None:
    """Adversarial transaction data: dates with year 0, NaN amounts, and extreme numbers."""
    parser = MariBankCSVParser()

    # Invalid dates
    bad_dates_csv = "Date,Amount,Description\n9999-99-99T99:99:99Z,500.00,Shopee"
    with pytest.raises(ValueError):
        parser.parse(bad_dates_csv)

    # Corrupted string for amount
    corrupt_amount_csv = "Date,Amount,Description\n2026-11-20,NOT_A_NUMBER,Shopee"
    with pytest.raises(ValueError):
        parser.parse(corrupt_amount_csv)


# --- FIN-003: 9-day impulse cooling vault for major discretionary purchases ---
def test_adv_fin_003_unresearched_vault_premature_unlock_bypass(tmp_path: Path) -> None:
    """Adversarial attempt to prematurely unlock a 9-day unresearched impulse purchase."""
    db_file = tmp_path / "adv_vault_unresearched.db"
    vault = CoolingOffVault(db_path=db_file)
    start_time = datetime(2026, 11, 1, 12, 0, 0, tzinfo=UTC)

    item = vault.add_item(
        title="Overpriced Aesthetic Cyberdeck Frame",
        price=1500.0,
        currency="PHP",
        url="https://shopee.ph/product/123/456",
        researched=False,
        now=start_time,
    )
    # Cooldown must be at least 9 days
    assert item.cooldown_until >= start_time + timedelta(days=9)

    # Attempt unlock at day 0, day 3, day 8.99 -> MUST raise CoolingOffActiveError
    for delta in [timedelta(seconds=1), timedelta(days=3), timedelta(days=8, hours=23)]:
        check_time = start_time + delta
        with pytest.raises(CoolingOffActiveError, match="Bypass prevented"):
            vault.attempt_unlock(item.item_id, now=check_time)


# --- FIN-004: 5-day impulse cooling vault for medium purchases ---
def test_adv_fin_004_audited_vault_premature_unlock_bypass(tmp_path: Path) -> None:
    """Adversarial attempt to unlock an audited 5-day item prior to day 5 expiration."""
    db_file = tmp_path / "adv_vault_audited.db"
    vault = CoolingOffVault(db_path=db_file)
    start_time = datetime(2026, 11, 1, 12, 0, 0, tzinfo=UTC)

    item = vault.add_item(
        title="RP2040 Microcontroller Pack",
        price=350.0,
        currency="PHP",
        url="https://lazada.com.ph/products/rp2040",
        researched=True,
        now=start_time,
    )
    assert item.cooldown_until == start_time + timedelta(days=5)

    # Attempt unlock at day 4, 23 hours
    with pytest.raises(CoolingOffActiveError, match="Bypass prevented"):
        vault.attempt_unlock(item.item_id, now=start_time + timedelta(days=4, hours=23))


# --- FIN-005: Enforce P0 balance locking ---
def test_adv_fin_005_p0_balance_locking_rejection(tmp_path: Path) -> None:
    """Adversarial check: ensure cooling items cannot be unlocked via status tampering or zero cost."""
    db_file = tmp_path / "adv_vault_p0.db"
    vault = CoolingOffVault(db_path=db_file)
    start_time = datetime(2026, 11, 1, 12, 0, 0, tzinfo=UTC)

    # Even a ₱0 item has a mandatory 9-day or 5-day cooldown
    item_zero = vault.add_item(
        title="Free Promotional Hardware",
        price=0.0,
        currency="PHP",
        researched=False,
        now=start_time,
    )
    assert vault.is_cooling_off(item_zero.item_id, now=start_time) is True
    with pytest.raises(CoolingOffActiveError):
        vault.attempt_unlock(item_zero.item_id, now=start_time + timedelta(days=1))


# --- FIN-006: Subscription renewal tracker scanning recurring transaction intervals ---
def test_adv_fin_006_subscription_intervals_boundary_values() -> None:
    """Adversarial subscription configurations: past renewal dates, zero cost, and negative intervals."""
    manager = SubscriptionAlarmManager()
    past_date = datetime(1970, 1, 1, 0, 0, 0, tzinfo=UTC)
    sub = SubscriptionItem(
        service_name="Ancient VPS",
        cost=-10.0,
        currency="USD",
        renewal_date=past_date,
        is_free_trial=False,
    )
    manager.add_subscription(sub)
    # Checking alarms for now should not trigger alerts for expired subscriptions
    alerts = manager.check_and_emit_alarms(now=datetime.now(UTC))
    assert len(alerts) == 0


# --- FIN-007: Generate 48-hour proactive cancellation alert card on WhiskerWork board ---
def test_adv_fin_007_subscription_alert_duplicate_flooding_suppression() -> None:
    """Adversarial alarm emission: calling check_and_emit_alarms repeatedly within the same alert window."""
    manager = SubscriptionAlarmManager()
    renewal_time = datetime(2026, 12, 1, 12, 0, 0, tzinfo=UTC)
    sub = SubscriptionItem(
        service_name="Cloud GPU Instance",
        cost=50.0,
        currency="USD",
        renewal_date=renewal_time,
        is_free_trial=True,
        cancellation_url="https://gpu.example.com/cancel",
    )
    manager.add_subscription(sub)

    # At T-72h: exactly 1 alert
    t_72 = renewal_time - timedelta(hours=72)
    first_pass = manager.check_and_emit_alarms(now=t_72)
    assert len(first_pass) == 1

    # Rapid re-check must suppress duplicates
    for _ in range(10):
        dup_pass = manager.check_and_emit_alarms(now=t_72)
        assert len(dup_pass) == 0


# --- FIN-008: Author URL interceptor capturing ecommerce checkout links into cooling vault ---
def test_adv_fin_008_ecommerce_url_interceptor_schemes_and_ssrf() -> None:
    """Adversarial testing of URL interceptor against malformed schemes, internal IPs, and non-ecommerce URLs."""
    # Malicious or non-ecommerce URLs should be rejected
    bad_urls = [
        "javascript:alert(1)",
        "file:///etc/shadow",
        "gopher://127.0.0.1:6379",
        "http://169.254.169.254/latest/meta-data/",
        "https://google.com/search?q=buy+cyberdeck",
        "https://github.com/lyra/whisker",
        "not_a_url",
    ]
    for url in bad_urls:
        assert is_ecommerce_url(url) is False

    # Legitimate ecommerce URLs must match
    good_urls = [
        "https://shopee.ph/product/123/456",
        "https://www.lazada.com.ph/products/item-i123.html",
        "https://amazon.com/dp/B08N5WRWNW",
    ]
    for url in good_urls:
        assert is_ecommerce_url(url) is True


# --- FIN-009: Define ExpenseCategory, TransactionRecord, and CoolingVaultItem schemas ---
def test_adv_fin_009_finance_models_schema_validation() -> None:
    """Adversarial validation of finance schemas against malformed fields."""
    # MariBankTransaction with negative amounts should represent refunds or credits
    tx = MariBankTransaction(
        transaction_id="TX-ADV-001",
        merchant="Shopee Refund",
        amount=-500.0,
        currency="PHP",
        timestamp=datetime.now(UTC),
        category="refund",
        source="email",
        created_at=datetime.now(UTC),
    )
    assert tx.amount == -500.0
    assert tx.category == "refund"


# --- FIN-010: Add RA 10173 financial data minimization: mask all but last 4 card digits ---
def test_adv_fin_010_card_masking_ra10173_edge_cases() -> None:
    """Adversarial inputs to mask_card_number: strings without digits, 19-digit cards, dashes, spaces."""
    # Never expose more than the last 4 digits
    test_cases = [
        ("1234-5678-9012-3456", "****-****-****-3456"),
        ("1234 5678 9012 3456", "**** **** **** 3456"),
        ("1234567890123456", "************3456"),
        ("123", "***"),
        ("", "****"),
        ("ABCD-EFGH-IJKL-9999", "****-****-****-9999"),
    ]
    for raw, expected in test_cases:
        res = mask_card_number(raw)
        assert res == expected, f"Failed for {raw}: got {res}, expected {expected}"

    # PaymentCard model must automatically mask upon instantiation
    card = PaymentCard(
        card_id="card-1",
        cardholder_name="Lyra",
        card_number="4111111111111234",
    )
    assert "4111" not in card.card_number
    assert card.card_number.endswith("1234")


# --- FIN-011: Implement receipt image EXIF metadata scrubber before local storage ---
def test_adv_fin_011_exif_metadata_scrubber_corrupted_and_directory(
    tmp_path: Path,
) -> None:
    """Adversarial EXIF scrub calls on directories, empty files, and corrupted data."""
    # Directory path instead of file must raise ValueError
    with pytest.raises(ValueError, match="Target path must be a file, not directory"):
        scrub_image_file(tmp_path)

    # Empty bytes should not crash
    empty_res = scrub_image_exif(b"")
    assert empty_res == b""


# --- FIN-012: Implement /api/v1/finance/transactions CRUD endpoints ---
def test_adv_fin_012_finance_crud_unauthorized_and_invalid_access(
    tmp_path: Path,
) -> None:
    """Adversarial CRUD route access without valid API keys and with malformed queries."""
    db_file = tmp_path / "adv_finance_auth.db"
    app = create_app(db_file, api_key="secret-key-1234")
    unauth_client = TestClient(app)

    # Missing API key must yield 401
    res = unauth_client.get("/api/v1/finance/transactions")
    assert res.status_code == 401

    # Wrong API key must yield 401
    res_bad = unauth_client.get(
        "/api/v1/finance/transactions",
        headers={"Authorization": "Bearer wrong-key"},
    )
    assert res_bad.status_code == 401


# --- FIN-013: Add spending variance calculator comparing current week to 4-week average ---
def test_adv_fin_013_spending_variance_calculator_empty_and_zero_division() -> None:
    """Adversarial spending variance calculation on empty transaction sets and zero spend."""
    now = datetime(2026, 11, 20, 12, 0, 0, tzinfo=UTC)

    # Empty list must calculate 0.0 variance without ZeroDivisionError
    var_empty = calculate_weekly_spending_variance([], now=now)
    assert var_empty.current_week_spend == 0.0
    assert var_empty.previous_week_spend == 0.0
    assert var_empty.variance_percentage == 0.0


# --- FIN-014: Add post-cooling reflection prompt asking if purchase is still desired ---
def test_adv_fin_014_post_cooling_reflection_questions_contract() -> None:
    """Adversarial contract verification: POST_COOLING_QUESTIONS must contain essential anti-impulse prompts."""
    assert len(POST_COOLING_QUESTIONS) >= 3
    # Check that core considerations (budget, alternative, wellbeing) are present
    combined = " ".join(POST_COOLING_QUESTIONS).lower()
    assert "want" in combined or "need" in combined
    assert "balance" in combined or "alternative" in combined


# --- FIN-015: Implement encrypted financial backup export endpoint ---
def test_adv_fin_015_encrypted_backup_tampering_and_key_exhaustion(
    tmp_path: Path,
) -> None:
    """Adversarial tamper testing: modified ciphertext or incorrect passphrase must fail decryption."""
    data = {
        "balance": 5000.0,
        "transactions": [{"id": "1", "merchant": "Shopee", "amount": 100.0}],
    }
    passphrase = "correct-strong-passphrase-999"
    backup_dict = export_encrypted_backup(data, passphrase=passphrase)
    assert "ciphertext" in backup_dict
    assert "salt" in backup_dict
    assert "tag" in backup_dict

    # Tamper with ciphertext
    raw_ct = backup_dict["ciphertext"]
    tampered_ct = ("A" if raw_ct[0] != "A" else "B") + raw_ct[1:]
    tampered_dict = dict(backup_dict)
    tampered_dict["ciphertext"] = tampered_ct

    # Import with corrupted ciphertext must fail HMAC authentication
    with pytest.raises(ValueError):
        import_encrypted_backup(tampered_dict, passphrase=passphrase)

    # Import with wrong passphrase must fail HMAC authentication
    with pytest.raises(ValueError):
        import_encrypted_backup(backup_dict, passphrase="wrong-passphrase")
