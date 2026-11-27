"""Comprehensive test suite for Whisker Finance Guard (LIFE-01B).

Covers:
1. MariBank-First email receipt parser (PHP default, USD for VPS/SaaS).
2. GCash rejection and blocking per personal security specifications.
3. MariBank balance tracking and expense deductions.
4. Subscription and free-trial alarm manager (T-72h, T-24h, T-2h, ntfy, KanbanCard).
5. ₱0 proportional impulse-buy cooling-off vault (9-day unresearched, 5-day audited,
   rounding rules, bypass prevention, SQLite persistence).
"""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from src.core.app import create_app
from src.finance.cooling_off import (
    CoolingOffActiveError,
    CoolingOffVault,
    calculate_cooldown_duration,
    is_ecommerce_url,
    round_remaining_cooldown,
)
from src.finance.models import (
    EmergencyBufferMetric,
    ExpenseBreakdown,
    MariBankTransaction,
    PaymentCard,
    StipendInvoiceRecord,
    mask_card_number,
)
from src.finance.receipt_scraper import (
    EmailReceiptScraper,
    GCashBlockedError,
    MariBankCSVParser,
    MariBankTracker,
    has_exif_metadata,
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

# ----------------------------------------------------------------------
# 1. MariBank Email Receipt Scraper & GCash Blocking Tests
# ----------------------------------------------------------------------


def test_maribank_receipt_parsing_php(tmp_path: Path) -> None:
    db_file = tmp_path / "maribank.db"
    tracker = MariBankTracker(db_path=db_file, initial_balance=10000.0)
    scraper = EmailReceiptScraper(tracker=tracker)

    email_body = """
    MariBank Transaction Confirmation
    You have successfully paid ₱1,250.50 to Shopee Philippines via MariBank Debit Card.
    Reference No: MB-20261118-9941
    Date: 2026-11-18T10:15:00Z
    """
    subject = "MariBank: Debit Card Payment Successful"
    tx = scraper.parse_receipt(email_body, subject=subject, sender="alerts@maribank.ph")

    assert tx.merchant == "Shopee"
    assert tx.amount == 1250.50
    assert tx.currency == "PHP"
    assert tx.category == "shopping"
    assert tx.transaction_id == "MB-20261118-9941"
    assert tracker.get_balance() == 10000.0 - 1250.50

    transactions = tracker.list_transactions()
    assert len(transactions) == 1
    assert transactions[0].merchant == "Shopee"
    assert transactions[0].amount == 1250.50


def test_shopee_and_shopee_vip_receipts() -> None:
    tracker = MariBankTracker(initial_balance=5000.0)
    scraper = EmailReceiptScraper(tracker=tracker)

    shopee_email = """
    Shopee Order Confirmed: Order #SPX12345678
    Total Amount Paid: ₱499.00 via MariBank Linked Account.
    Items: Electronics components for cyberdeck.
    """
    tx_shopee = scraper.parse_receipt(shopee_email, subject="Shopee Order Confirmation")
    assert tx_shopee.merchant == "Shopee"
    assert tx_shopee.amount == 499.00
    assert tx_shopee.currency == "PHP"
    assert tx_shopee.category == "shopping"

    vip_email = """
    Welcome to Shopee VIP!
    Membership renewal fee ₱199.00 charged to your MariBank account.
    Order ID: VIP-8812
    """
    tx_vip = scraper.parse_receipt(vip_email, subject="Shopee VIP Renewal Notice")
    assert tx_vip.merchant == "Shopee VIP"
    assert tx_vip.amount == 199.00
    assert tx_vip.category == "shopping"


def test_lazada_and_steam_receipts() -> None:
    tracker = MariBankTracker(initial_balance=10000.0)
    scraper = EmailReceiptScraper(tracker=tracker)

    lazada_email = """
    Your Lazada package has been processed!
    Payment Received: ₱1,850.00
    Merchant: MakerLab Electronics
    Payment Channel: MariBank QRPh
    """
    tx_lazada = scraper.parse_receipt(lazada_email, subject="Lazada Order Confirmation")
    assert tx_lazada.merchant == "Lazada"
    assert tx_lazada.amount == 1850.00
    assert tx_lazada.currency == "PHP"
    assert tx_lazada.category == "shopping"

    steam_email = """
    Thank you for your recent transaction on Steam!
    Total: ₱1,200.00
    Payment method: MariBank Virtual Card
    Confirmation: 99182390124
    """
    tx_steam = scraper.parse_receipt(steam_email, subject="Your Steam Purchase Receipt")
    assert tx_steam.merchant == "Steam"
    assert tx_steam.amount == 1200.00
    assert tx_steam.currency == "PHP"
    assert tx_steam.category == "gaming"


def test_foreign_vps_usd_receipts() -> None:
    tracker = MariBankTracker(initial_balance=500.0)
    scraper = EmailReceiptScraper(tracker=tracker)

    vps_email = """
    DigitalFyre Kuro Neko Edge Node Invoice #10291
    Amount Paid: $6.00 USD
    Payment method: Debit Card
    Timestamp: 2026-11-18T04:00:00Z
    """
    tx_vps = scraper.parse_receipt(
        vps_email,
        subject="DigitalFyre Service Invoice Receipt",
        sender="billing@digitalfyre.net",
    )
    assert tx_vps.merchant == "Digitalfyre"
    assert tx_vps.amount == 6.00
    assert tx_vps.currency == "USD"
    assert tx_vps.category == "vps"

    pulsed_email = """
    Pulsed Media Seedbox Invoice Paid
    Amount: $15.00
    Thank you for your business.
    """
    tx_pulsed = scraper.parse_receipt(
        pulsed_email, subject="Invoice #4912 Paid - Pulsed Media"
    )
    assert tx_pulsed.merchant == "Pulsed Media"
    assert tx_pulsed.amount == 15.00
    assert tx_pulsed.currency == "USD"
    assert tx_pulsed.category == "vps"


def test_gcash_explicit_blocking_and_rejection() -> None:
    tracker = MariBankTracker(initial_balance=1000.0)
    scraper = EmailReceiptScraper(tracker=tracker)

    # 1. GCash in sender
    with pytest.raises(
        GCashBlockedError, match="GCash transactions are blocked and banned"
    ):
        scraper.parse_receipt(
            "Payment confirmed ₱200", subject="Transaction", sender="no-reply@gcash.com"
        )

    # 2. GCash in subject
    with pytest.raises(
        GCashBlockedError, match="GCash transactions are blocked and banned"
    ):
        scraper.parse_receipt(
            "You sent ₱500 to Juan",
            subject="GCash Money Sent",
            sender="alerts@domain.ph",
        )

    # 3. GCash in email body
    with pytest.raises(
        GCashBlockedError, match="GCash transactions are blocked and banned"
    ):
        scraper.parse_receipt(
            "Transaction via G-Xchange (GCash) account completed. ₱100.00",
            subject="Receipt",
        )

    # Verify balance was unaffected
    assert tracker.get_balance() == 1000.0
    assert len(tracker.list_transactions()) == 0


# ----------------------------------------------------------------------
# 2. Subscription & Free-Trial Alarm Manager Tests
# ----------------------------------------------------------------------


def test_subscription_detection_from_email() -> None:
    manager = SubscriptionAlarmManager()

    email_trial = """
    Welcome to Pro VPS Monitor! Your free trial has started.
    Your 14-day trial ends on 2026-12-01.
    You will be charged $12.00 USD monthly unless cancelled.
    To manage or cancel your subscription: https://vpsmonitor.example.com/cancel-subscription
    """
    sub = manager.detect_from_email(
        email_trial,
        subject="Your Free Trial has started!",
        sender="no-reply@vpsmonitor.example.com",
    )
    assert sub is not None
    assert sub.is_free_trial is True
    assert sub.cost == 12.00
    assert sub.currency == "USD"
    assert sub.cancellation_url == "https://vpsmonitor.example.com/cancel-subscription"
    assert sub.billing_cycle == "trial"

    email_recurring = """
    Notice: Your domain renewal renews automatically on 2026-11-25.
    Upcoming charge: ₱850.00
    Manage billing settings at: https://registrar.example.ph/billing/manage
    """
    sub2 = manager.detect_from_email(
        email_recurring, subject="Automatic renewal notice for domain.ph"
    )
    assert sub2 is not None
    assert sub2.is_free_trial is False
    assert sub2.cost == 850.00
    assert sub2.currency == "PHP"
    assert "registrar.example.ph" in sub2.cancellation_url


def test_subscription_alarms_t72_t24_t2() -> None:
    dispatched_notifications: list[dict[str, Any]] = []

    def fake_ntfy_sender(base_url: str, topic: str, title: str, message: str) -> None:
        dispatched_notifications.append(
            {
                "base_url": base_url,
                "topic": topic,
                "title": title,
                "message": message,
            }
        )

    manager = SubscriptionAlarmManager(ntfy_sender=fake_ntfy_sender)

    # Renewal set to 2026-11-20 12:00:00 UTC
    renewal_time = datetime(2026, 11, 20, 12, 0, 0, tzinfo=UTC)
    sub = SubscriptionItem(
        service_name="Test SaaS Service",
        cost=25.00,
        currency="USD",
        renewal_date=renewal_time,
        is_free_trial=True,
        cancellation_url="https://testsaas.com/cancel",
    )
    manager.add_subscription(sub)

    # 1. Current time is before T-72h (e.g. 4 days before) -> 0 alerts
    t_minus_4d = renewal_time - timedelta(days=4)
    alerts = manager.check_and_emit_alarms(now=t_minus_4d)
    assert len(alerts) == 0
    assert len(dispatched_notifications) == 0

    # 2. Current time reaches T-72h (3 days before renewal: 2026-11-17 12:00:00 UTC)
    t_minus_72h = renewal_time - timedelta(hours=72)
    alerts_72 = manager.check_and_emit_alarms(now=t_minus_72h)
    assert len(alerts_72) == 1
    assert alerts_72[0].alert_stage == "T-72h"
    assert alerts_72[0].service_name == "Test SaaS Service"
    assert alerts_72[0].card.priority == "high"
    assert alerts_72[0].card.assigned_tier == "tier_1"
    assert "https://testsaas.com/cancel" in alerts_72[0].card.description
    assert len(dispatched_notifications) == 1
    assert "[T-72h]" in dispatched_notifications[0]["title"]

    # Calling again at the same time does not duplicate alert
    dup_alerts = manager.check_and_emit_alarms(now=t_minus_72h)
    assert len(dup_alerts) == 0

    # 3. Current time reaches T-24h (1 day before renewal: 2026-11-19 12:00:00 UTC)
    t_minus_24h = renewal_time - timedelta(hours=24)
    alerts_24 = manager.check_and_emit_alarms(now=t_minus_24h)
    assert len(alerts_24) == 1
    assert alerts_24[0].alert_stage == "T-24h"
    assert len(dispatched_notifications) == 2
    assert "[T-24h]" in dispatched_notifications[1]["title"]

    # 4. Current time reaches T-2h (2 hours before renewal: 2026-11-20 10:00:00 UTC)
    t_minus_2h = renewal_time - timedelta(hours=2)
    alerts_2 = manager.check_and_emit_alarms(now=t_minus_2h)
    assert len(alerts_2) == 1
    assert alerts_2[0].alert_stage == "T-2h"
    assert len(dispatched_notifications) == 3
    assert "[T-2h]" in dispatched_notifications[2]["title"]

    # 5. After renewal time, no more alerts
    t_after = renewal_time + timedelta(hours=1)
    alerts_after = manager.check_and_emit_alarms(now=t_after)
    assert len(alerts_after) == 0


# ----------------------------------------------------------------------
# 3. ₱0 Proportional Impulse-Buy Cooling-Off Vault Tests
# ----------------------------------------------------------------------


def test_cooldown_duration_unresearched_vs_audited() -> None:
    # ₱0 baseline: 9 days unresearched, 5 days audited
    d_unresearched = calculate_cooldown_duration(price=0.0, researched=False)
    assert d_unresearched == timedelta(days=9)

    d_audited = calculate_cooldown_duration(price=0.0, researched=True)
    assert d_audited == timedelta(days=5)

    # When price is below or at base reference price (1000 PHP)
    d_500 = calculate_cooldown_duration(
        price=500.0, researched=False, base_reference_price=1000.0
    )
    assert d_500 == timedelta(days=9)

    # When price exceeds reference price: proportional scaling
    d_expensive = calculate_cooldown_duration(
        price=3000.0, researched=False, base_reference_price=1000.0
    )
    # scale = 1.0 + (3000 - 1000) / 2000 = 2.0 -> 9 * 2.0 = 18 days
    assert d_expensive == timedelta(days=18)

    d_expensive_audited = calculate_cooldown_duration(
        price=3000.0, researched=True, base_reference_price=1000.0
    )
    # 5 * 2.0 = 10 days
    assert d_expensive_audited == timedelta(days=10)


def test_round_remaining_cooldown_rules() -> None:
    # Rule: Rounded up to nearest day if >= 12h remaining, or next hour if < 12h.
    # Case 1: Exactly 12 hours remaining -> rounded to 1 day
    assert round_remaining_cooldown(timedelta(hours=12)) == timedelta(days=1)

    # Case 2: 14 hours remaining -> rounded to 1 day
    assert round_remaining_cooldown(timedelta(hours=14)) == timedelta(days=1)

    # Case 3: 1 day and 2 hours (26 hours) -> >= 12h -> rounded up to 2 days
    assert round_remaining_cooldown(timedelta(days=1, hours=2)) == timedelta(days=2)

    # Case 4: 7 days and 18 hours -> >= 12h -> rounded up to 8 days
    assert round_remaining_cooldown(timedelta(days=7, hours=18)) == timedelta(days=8)


@pytest.mark.parametrize(
    ("remaining", "expected"),
    [
        (timedelta(seconds=1), timedelta(hours=1)),
        (timedelta(minutes=59, seconds=59), timedelta(hours=1)),
        (timedelta(hours=1), timedelta(hours=1)),
        (timedelta(hours=1, seconds=1), timedelta(hours=2)),
        (timedelta(hours=11, minutes=59, seconds=59), timedelta(hours=12)),
        (timedelta(hours=12), timedelta(days=1)),
        (timedelta(hours=12, seconds=1), timedelta(days=1)),
        (timedelta(hours=24), timedelta(days=1)),
        (timedelta(hours=24, seconds=1), timedelta(days=2)),
    ],
)
def test_round_remaining_cooldown_boundaries(
    remaining: timedelta, expected: timedelta
) -> None:
    assert round_remaining_cooldown(remaining) == expected


@pytest.mark.parametrize(
    ("price", "researched", "expected"),
    [
        (0.0, False, timedelta(days=9)),
        (0.0, True, timedelta(days=5)),
        (-500.0, False, timedelta(days=9)),
        (-500.0, True, timedelta(days=5)),
        (1000.0, False, timedelta(days=9)),
        (1000.0, True, timedelta(days=5)),
        (1001.0, False, timedelta(days=9) * (1.0 + 1.0 / 2000.0)),
    ],
)
def test_calculate_cooldown_duration_boundaries(
    price: float, researched: bool, expected: timedelta
) -> None:
    assert calculate_cooldown_duration(price=price, researched=researched) == expected

    # Case 5: 11 hours 59 minutes (< 12 hours) -> rounded up to 12 hours
    assert round_remaining_cooldown(timedelta(hours=11, minutes=59)) == timedelta(
        hours=12
    )

    # Case 6: 4 hours 15 minutes (< 12 hours) -> rounded up to 5 hours
    assert round_remaining_cooldown(timedelta(hours=4, minutes=15)) == timedelta(
        hours=5
    )

    # Case 7: 20 minutes (< 12 hours) -> rounded up to 1 hour
    assert round_remaining_cooldown(timedelta(minutes=20)) == timedelta(hours=1)

    # Case 8: Expired (<= 0)
    assert round_remaining_cooldown(timedelta(seconds=0)) == timedelta(0)
    assert round_remaining_cooldown(timedelta(seconds=-100)) == timedelta(0)


def test_cooling_off_vault_lifecycle_and_bypass_prevention(tmp_path: Path) -> None:
    db_file = tmp_path / "cooling_off_vault.db"
    vault = CoolingOffVault(db_path=db_file)

    start_time = datetime(2026, 11, 1, 10, 0, 0, tzinfo=UTC)

    # Add unresearched item (cooldown = 9 days)
    item_unresearched = vault.add_item(
        title="Impulse Retro Cyberdeck Keycaps",
        price=850.0,
        currency="PHP",
        url="https://store.example.com/keycaps",
        researched=False,
        notes="Looked aesthetic on Twitter",
        now=start_time,
    )
    assert item_unresearched.researched is False
    assert item_unresearched.cooldown_until == start_time + timedelta(days=9)
    assert vault.is_cooling_off(item_unresearched.item_id, now=start_time) is True

    # Add audited/compared item (cooldown = 5 days)
    item_audited = vault.add_item(
        title="Compute Module 5 (CM5) Carrier Board",
        price=1800.0,
        currency="PHP",
        url="https://store.example.com/cm5-carrier",
        researched=True,
        notes="Compared CM5 vs Orange Pi Zero 3; fits WhiskerFrame thermal budget",
        now=start_time,
        base_reference_price=10000.0,  # Below reference, base 5 days applies
    )
    assert item_audited.researched is True
    assert item_audited.cooldown_until == start_time + timedelta(days=5)

    # 1. Attempt unlock during active cooling-off -> MUST RAISE CoolingOffActiveError
    mid_time = start_time + timedelta(days=2)
    with pytest.raises(CoolingOffActiveError, match="Bypass prevented"):
        vault.attempt_unlock(item_unresearched.item_id, now=mid_time)

    # Remaining cooldown check on unresearched item (7 days left)
    rem_days = vault.get_remaining_cooldown(item_unresearched.item_id, now=mid_time)
    assert rem_days == timedelta(days=7)

    # 2. Audited item completes 5 days -> unlock allowed at day 5
    unlock_time_audited = start_time + timedelta(days=5, minutes=1)
    unlocked_audited = vault.attempt_unlock(
        item_audited.item_id, now=unlock_time_audited
    )
    assert unlocked_audited.status == "unlocked"
    assert unlocked_audited.unlocked_at is not None
    assert vault.is_cooling_off(item_audited.item_id, now=unlock_time_audited) is False

    # 3. Unresearched item still blocked at day 5
    with pytest.raises(CoolingOffActiveError, match="Bypass prevented"):
        vault.attempt_unlock(item_unresearched.item_id, now=unlock_time_audited)

    # 4. At day 9, unresearched item can be unlocked
    unlock_time_unresearched = start_time + timedelta(days=9, seconds=10)
    unlocked_unresearched = vault.attempt_unlock(
        item_unresearched.item_id, now=unlock_time_unresearched
    )
    assert unlocked_unresearched.status == "unlocked"

    # 5. Rejecting an impulse buy during cooling off
    item_to_cancel = vault.add_item(
        title="Unnecessary Novelty Gadget",
        price=450.0,
        now=start_time,
    )
    rejected = vault.reject_item(
        item_to_cancel.item_id, reason="Realized I do not need it"
    )
    assert rejected.status == "rejected"
    assert "Realized I do not need it" in rejected.notes

    # 6. WhiskerWork KanbanCard creation
    card = vault.create_whiskerwork_card(item_unresearched.item_id)
    assert card.priority == "medium"
    assert card.assigned_tier == "tier_1"
    assert "Retro Cyberdeck Keycaps" in card.title

    vault.close()

    # 7. Persistence verification: reopen db and verify state survives
    reopened = CoolingOffVault(db_path=db_file)
    persisted = reopened.get_item(item_unresearched.item_id)
    assert persisted is not None
    assert persisted.status == "unlocked"
    reopened.close()


# ----------------------------------------------------------------------
# 4. MariBank CSV Statement Parser Tests (FIN-001 & FIN-002)
# ----------------------------------------------------------------------


def test_maribank_csv_statement_parser(tmp_path: Path) -> None:
    csv_text = """Transaction Date,Description,Amount,Reference ID
2026-11-18 14:30:00,Shopee Pay Merchant,1450.75,MB-TXN-001
2026-11-19 09:12:00,MakerLab Electronics,820.00,MB-TXN-002
2026-11-20 18:00:00,Steam Purchase,1200.00,MB-TXN-003
"""
    db_file = tmp_path / "maribank_csv.db"
    tracker = MariBankTracker(db_path=db_file, initial_balance=10000.0)

    # 1. Parse without auto-deduct
    txs = tracker.parse_csv(csv_text, auto_deduct=False)
    assert len(txs) == 3
    assert txs[0].merchant == "Shopee"
    assert txs[0].amount == 1450.75
    assert txs[0].currency == "PHP"
    assert txs[0].category == "shopping"
    assert txs[0].transaction_id == "MB-TXN-001"
    assert tracker.get_balance() == 10000.0

    # 2. Parse with auto-deduct
    txs_deducted = tracker.parse_csv(csv_text, auto_deduct=True)
    assert len(txs_deducted) == 3
    expected_balance = 10000.0 - (1450.75 + 820.00 + 1200.00)
    assert round(tracker.get_balance(), 2) == round(expected_balance, 2)
    tracker.close()


def test_maribank_csv_header_variations_and_validation() -> None:
    csv_alt = """Date,Merchant,Amount (PHP),Ref No
2026-11-10T12:00:00Z,Lazada Order,499.00,REF-991
"""
    parser = MariBankCSVParser()
    txs = parser.parse(csv_alt)
    assert len(txs) == 1
    assert txs[0].merchant == "Lazada"
    assert txs[0].amount == 499.00
    assert txs[0].transaction_id == "REF-991"

    # Missing mandatory column raises ValueError
    csv_invalid = """Date,Merchant
2026-11-10,Unknown
"""
    with pytest.raises(ValueError, match="missing required headers"):
        parser.parse(csv_invalid)


def test_maribank_csv_directory_or_invalid_path_raises_valueerror(
    tmp_path: Path,
) -> None:
    parser = MariBankCSVParser()
    with pytest.raises(ValueError, match="Target path must be a file, not directory"):
        parser.parse(tmp_path)

    with pytest.raises(ValueError, match="Target path must be a file, not directory"):
        parser.parse("")

    with pytest.raises(ValueError, match="Target path must be a file, not directory"):
        parser.parse(str(tmp_path))

    with pytest.raises(ValueError, match="Target path must be a file, not directory"):
        scrub_image_file(tmp_path)


def test_maribank_csv_refund_credit_sign_and_balance_increase(tmp_path: Path) -> None:
    csv_text = """Date,Description,Amount,Reference ID
2026-11-18 10:00:00,Shopee Pay Merchant,1000.00,MB-TXN-101
2026-11-19 12:00:00,Shopee Refund,-300.00,MB-TXN-102
2026-11-20 14:00:00,Refund from Merchant,200.00,MB-TXN-103
2026-11-21 16:00:00,Cashback Reward,(150.00),MB-TXN-104
"""
    db_file = tmp_path / "maribank_refund.db"
    tracker = MariBankTracker(db_path=db_file, initial_balance=5000.0)

    txs = tracker.parse_csv(csv_text, auto_deduct=True)
    assert len(txs) == 4
    # Expense
    assert txs[0].amount == 1000.0
    assert txs[0].category == "shopping"
    # Refunds / Credits have negative amounts
    assert txs[1].amount == -300.0
    assert txs[1].category == "refund"
    assert txs[2].amount == -200.0
    assert txs[2].category == "refund"
    assert txs[3].amount == -150.0
    assert txs[3].category == "refund"

    # Initial 5000 - 1000 + 300 + 200 + 150 = 4650.0
    assert tracker.get_balance() == 4650.0
    tracker.close()


def test_maribank_csv_invalid_date_raises_valueerror() -> None:
    parser = MariBankCSVParser()
    csv_data = "Date,Amount,Description\nINVALID_DATE,100.00,Test"
    with pytest.raises(ValueError, match="Invalid or unparseable transaction date"):
        parser.parse(csv_data)


# ----------------------------------------------------------------------
# 5. ₱0 Proportional Vault Balance Locking Tests (FIN-003, FIN-004, FIN-005)
# ----------------------------------------------------------------------


def test_cooling_off_vault_p0_balance_locking(tmp_path: Path) -> None:
    db_file = tmp_path / "vault_locking.db"
    vault = CoolingOffVault(db_path=db_file)
    now = datetime(2026, 11, 1, 10, 0, 0, tzinfo=UTC)

    assert vault.get_locked_balance() == 0.0
    assert vault.get_available_balance(15000.0) == 15000.0

    # Add item 1: ₱2,500
    item1 = vault.add_item(title="Mechanical Switch Set", price=2500.0, now=now)
    assert vault.get_locked_balance() == 2500.0
    assert vault.get_available_balance(15000.0) == 12500.0

    # Add item 2: ₱1,200
    item2 = vault.add_item(title="Trackball Module", price=1200.0, now=now)
    assert vault.get_locked_balance() == 3700.0
    assert vault.get_available_balance(15000.0) == 11300.0

    # Reject item 1 -> releases locked funds
    vault.reject_item(item1.item_id, reason="Changed mind")
    assert vault.get_locked_balance() == 1200.0
    assert vault.get_available_balance(15000.0) == 13800.0

    # Fast forward item 2 to completion and unlock -> releases locked funds
    later = now + timedelta(days=20)
    vault.attempt_unlock(item2.item_id, now=later)
    assert vault.get_locked_balance() == 0.0
    assert vault.get_available_balance(15000.0) == 15000.0
    vault.close()


# ----------------------------------------------------------------------
# 6. Ecommerce Interceptor & Post-Cooling Reflection (FIN-008 & FIN-014)
# ----------------------------------------------------------------------


def test_ecommerce_link_interceptor(tmp_path: Path) -> None:
    db_file = tmp_path / "ecommerce_interceptor.db"
    vault = CoolingOffVault(db_path=db_file)

    assert is_ecommerce_url("https://shopee.ph/product/123/456") is True
    assert is_ecommerce_url("https://www.lazada.com.ph/products/item.html") is True
    assert is_ecommerce_url("https://amazon.com/dp/B000123") is True
    assert is_ecommerce_url("https://aliexpress.com/item/1000.html") is True
    assert is_ecommerce_url("https://tiktok.com/@shop/product/99") is True
    assert is_ecommerce_url("https://temu.com/goods.html") is True
    assert is_ecommerce_url("https://github.com/lyra/whisker") is False

    # Intercept ecommerce URL
    intercepted, item = vault.intercept_link(
        url="https://shopee.ph/product/8812/9901",
        title="Soldering Iron TS101",
        price=2100.0,
        notes="Impulse cart checkout",
    )
    assert intercepted is True
    assert item is not None
    assert item.title == "Soldering Iron TS101"
    assert item.price == 2100.0
    assert item.status == "cooling_off"

    # Non-ecommerce URL is ignored
    not_intercepted, none_item = vault.intercept_link(url="https://docs.whisker.local")
    assert not_intercepted is False
    assert none_item is None
    vault.close()


def test_post_cooling_reflection_prompt_workflow(tmp_path: Path) -> None:
    db_file = tmp_path / "reflection.db"
    vault = CoolingOffVault(db_path=db_file)
    start_time = datetime(2026, 11, 1, 8, 0, 0, tzinfo=UTC)

    item = vault.add_item(
        title="Aesthetic Cyberdeck Screws",
        price=350.0,
        researched=True,  # 5-day cooldown
        now=start_time,
    )

    # 1. During cooldown, reflection is blocked
    with pytest.raises(CoolingOffActiveError, match="Bypass prevented"):
        vault.get_reflection_prompt(item.item_id, now=start_time + timedelta(days=2))

    # 2. After cooldown completes, reflection prompt is accessible
    ready_time = start_time + timedelta(days=5, hours=1)
    prompt_data = vault.get_reflection_prompt(item.item_id, now=ready_time)
    assert prompt_data["status"] == "ready_for_reflection"
    assert len(prompt_data["questions"]) >= 3

    # 3. Submit reflection with rejection
    answers = [
        "I already have enough screws",
        "Not aligned with current goals",
        "Will save the money",
    ]
    rejected_item = vault.submit_reflection(
        item.item_id, answers=answers, confirm=False, now=ready_time
    )
    assert rejected_item.status == "rejected"
    assert "Post-cooling reflection cancelled" in rejected_item.notes

    # 4. Another item submitted with confirmation unlocks
    item2 = vault.add_item(
        title="LiPo Battery 3000mAh", price=600.0, researched=True, now=start_time
    )
    unlocked_item = vault.submit_reflection(
        item2.item_id, answers=["Crucial power source"], confirm=True, now=ready_time
    )
    assert unlocked_item.status == "unlocked"
    vault.close()


# ----------------------------------------------------------------------
# 7. Proactive 48-Hour Cancellation Alerts Tests (FIN-006 & FIN-007)
# ----------------------------------------------------------------------


def test_subscription_proactive_48h_cancellation_alerts() -> None:
    dispatched_notifications: list[dict[str, Any]] = []

    def fake_ntfy_sender(base_url: str, topic: str, title: str, message: str) -> None:
        dispatched_notifications.append({"title": title, "message": message})

    manager = SubscriptionAlarmManager(ntfy_sender=fake_ntfy_sender)
    renewal_time = datetime(2026, 11, 20, 10, 0, 0, tzinfo=UTC)
    sub = SubscriptionItem(
        service_name="Cloud Backup Tier",
        cost=350.0,
        currency="PHP",
        renewal_date=renewal_time,
        is_free_trial=False,
        cancellation_url="https://cloud.example.ph/cancel",
    )
    manager.add_subscription(sub)

    # At T-50h, no alert
    t_minus_50h = renewal_time - timedelta(hours=50)
    alerts_50h = manager.check_proactive_cancellation_alerts(
        hours_before=48, now=t_minus_50h
    )
    assert len(alerts_50h) == 0

    # At T-48h, proactive alert is emitted
    t_minus_48h = renewal_time - timedelta(hours=48)
    alerts_48h = manager.check_proactive_cancellation_alerts(
        hours_before=48, now=t_minus_48h
    )
    assert len(alerts_48h) == 1
    assert alerts_48h[0].alert_stage == "T-48h"
    assert alerts_48h[0].service_name == "Cloud Backup Tier"
    assert alerts_48h[0].cancellation_url == "https://cloud.example.ph/cancel"
    assert len(dispatched_notifications) == 1
    assert "[T-48h]" in dispatched_notifications[0]["title"]
    assert "https://cloud.example.ph/cancel" in dispatched_notifications[0]["message"]

    # Calling again does not duplicate
    dup = manager.check_proactive_cancellation_alerts(hours_before=48, now=t_minus_48h)
    assert len(dup) == 0
    manager.close()


# ----------------------------------------------------------------------
# 8. RA 10173 Data Minimization & Domain Models Tests (FIN-009 & FIN-010)
# ----------------------------------------------------------------------


def test_ra_10173_card_number_masking() -> None:
    # 1. Standard dashes
    assert mask_card_number("1234-5678-9012-3456") == "****-****-****-3456"
    # 2. Spaces
    assert mask_card_number("1234 5678 9012 3456") == "**** **** **** 3456"
    # 3. Continuous digits
    assert mask_card_number("1234567890123456") == "************3456"
    # 4. Short / empty string
    assert mask_card_number("12") == "**"
    assert mask_card_number("") == "****"

    # PaymentCard auto-masking on instantiation
    card = PaymentCard(
        card_id="card-001",
        cardholder_name="Lyra",
        card_number="5500-1234-5678-9999",
        card_type="debit",
        bank="MariBank",
    )
    assert card.card_number == "****-****-****-9999"


def test_finance_domain_schemas() -> None:
    breakdown = ExpenseBreakdown(
        category="vps",
        total_amount=1500.0,
        transaction_count=2,
        percentage=25.0,
    )
    assert breakdown.category == "vps"
    assert breakdown.total_amount == 1500.0

    buffer_metric = EmergencyBufferMetric(
        current_balance=35000.0,
        monthly_burn_rate=10000.0,
        runway_months=3.5,
        status="healthy",
        visual_gauge="[=====>    ]",
    )
    assert buffer_metric.runway_months == 3.5

    invoice = StipendInvoiceRecord(
        invoice_id="inv-001",
        source_or_client="DOST Stipend",
        amount=8000.0,
        due_date=datetime(2026, 12, 1, tzinfo=UTC),
    )
    assert invoice.source_or_client == "DOST Stipend"
    assert invoice.status == "pending"


# ----------------------------------------------------------------------
# 9. Receipt Image EXIF Scrubber Tests (FIN-011)
# ----------------------------------------------------------------------


def test_receipt_image_exif_scrubber(tmp_path: Path) -> None:
    # 1. Synthetic JPEG with APP1 Exif marker
    fake_exif_payload = b"Exif\x00\x00CameraMetadataHere"
    app1_marker = (
        b"\xff\xe1"
        + len(fake_exif_payload + b"\x00\x02").to_bytes(2, "big")
        + fake_exif_payload
    )
    jpeg_with_exif = (
        b"\xff\xd8" + app1_marker + b"\xff\xdb\x00\x04\x01\x02" + b"\xff\xd9"
    )

    assert has_exif_metadata(jpeg_with_exif) is True
    scrubbed_jpeg = scrub_image_exif(jpeg_with_exif)
    assert has_exif_metadata(scrubbed_jpeg) is False
    assert b"CameraMetadataHere" not in scrubbed_jpeg

    # 2. File scrubbing on disk
    src_img = tmp_path / "raw_receipt.jpg"
    src_img.write_bytes(jpeg_with_exif)
    scrubbed_path = scrub_image_file(src_img)
    assert has_exif_metadata(scrubbed_path.read_bytes()) is False


# ----------------------------------------------------------------------
# 10. Weekly Spending Variance Calculator Tests (FIN-013)
# ----------------------------------------------------------------------


def test_weekly_spending_variance_calculator() -> None:
    now = datetime(2026, 11, 25, 12, 0, 0, tzinfo=UTC)

    # Current week transactions (last 7 days)
    t1 = MariBankTransaction(
        id=1,
        merchant="Shopee",
        amount=1200.0,
        currency="PHP",
        timestamp=now - timedelta(days=2),
        category="shopping",
        source="email",
        created_at=now,
    )
    t2 = MariBankTransaction(
        id=2,
        merchant="Lazada",
        amount=800.0,
        currency="PHP",
        timestamp=now - timedelta(days=4),
        category="shopping",
        source="email",
        created_at=now,
    )
    # Previous week transactions (8-14 days ago)
    t3 = MariBankTransaction(
        id=3,
        merchant="Steam",
        amount=1500.0,
        currency="PHP",
        timestamp=now - timedelta(days=10),
        category="gaming",
        source="email",
        created_at=now,
    )

    variance = calculate_weekly_spending_variance([t1, t2, t3], now=now)
    assert variance.current_week_spend == 2000.0
    assert variance.previous_week_spend == 1500.0
    assert variance.variance_amount == 500.0
    assert variance.variance_percentage == round((500.0 / 1500.0) * 100.0, 2)
    assert variance.trend == "increased"


# ----------------------------------------------------------------------
# 11. Authenticated Encrypted Backup Export & Import (FIN-015)
# ----------------------------------------------------------------------


def test_encrypted_backup_export_and_import() -> None:
    secret_data = {
        "balance": 24500.75,
        "cards": [{"bank": "MariBank", "masked": "****-****-****-1234"}],
        "subscriptions": [{"name": "VPS Kuro Neko", "cost": 6.0}],
    }
    passphrase = "master-whisker-vault-key-2026"

    # Export
    bundle = export_encrypted_backup(secret_data, passphrase)
    assert bundle["format"] == "whisker-encrypted-finance-backup"
    assert "ciphertext" in bundle
    assert "tag" in bundle

    # Import
    restored = import_encrypted_backup(bundle, passphrase)
    assert restored["balance"] == 24500.75
    assert restored["cards"][0]["bank"] == "MariBank"
    assert restored["subscriptions"][0]["name"] == "VPS Kuro Neko"

    # Wrong passphrase raises ValueError
    with pytest.raises(ValueError, match="Decryption failed"):
        import_encrypted_backup(bundle, "wrong-passphrase")

    # Tampered ciphertext fails authentication
    tampered_bundle = dict(bundle)
    tampered_bundle["ciphertext"] = "YWJjZGVm"  # corrupted base64
    with pytest.raises(ValueError, match="Decryption failed"):
        import_encrypted_backup(tampered_bundle, passphrase)


# ----------------------------------------------------------------------
# 12. FastAPI Finance Suite Endpoints Tests (FIN-012, FIN-013, FIN-015)
# ----------------------------------------------------------------------


def test_fastapi_finance_routes(tmp_path: Path) -> None:
    api_key = "test-finance-secret-key"
    app = create_app(db_path=tmp_path / "whisker_core.db", api_key=api_key)

    with TestClient(app, headers={"Authorization": f"Bearer {api_key}"}) as client:
        # 1. Balance Summary
        res_bal = client.get("/api/v1/finance/balance")
        assert res_bal.status_code == 200
        assert "total_balance" in res_bal.json()
        assert "locked_balance" in res_bal.json()

        # Update balance
        set_bal = client.post("/api/v1/finance/balance", json={"balance": 18000.0})
        assert set_bal.status_code == 200
        assert set_bal.json()["balance"] == 18000.0

        # 2. Record Transaction
        tx_res = client.post(
            "/api/v1/finance/transactions",
            json={
                "merchant": "MakerLab",
                "amount": 1500.0,
                "currency": "PHP",
                "category": "hardware",
            },
        )
        assert tx_res.status_code == 201
        assert tx_res.json()["merchant"] == "MakerLab"

        # List transactions
        list_tx = client.get("/api/v1/finance/transactions")
        assert list_tx.status_code == 200
        assert len(list_tx.json()) >= 1

        # 3. Receipt parser with GCash rejection
        receipt_email = """
        MariBank Confirmation: Paid ₱350.00 to Shopee
        Date: 2026-11-20
        """
        parse_res = client.post(
            "/api/v1/finance/receipts/parse",
            json={"email_text": receipt_email, "subject": "MariBank Notification"},
        )
        assert parse_res.status_code == 200
        assert parse_res.json()["merchant"] == "Shopee"

        # GCash is blocked with 400
        gcash_res = client.post(
            "/api/v1/finance/receipts/parse",
            json={"email_text": "GCash wallet payment ₱200", "subject": "Receipt"},
        )
        assert gcash_res.status_code == 400
        assert "GCash transactions are blocked and banned" in gcash_res.json()["detail"]

        # 4. Subscriptions CRUD & proactive alerts
        sub_res = client.post(
            "/api/v1/finance/subscriptions",
            json={
                "service_name": "Proton VPN",
                "cost": 299.0,
                "currency": "PHP",
                "renewal_date": (datetime.now(UTC) + timedelta(hours=36)).isoformat(),
                "cancellation_url": "https://account.proton.me/cancel",
            },
        )
        assert sub_res.status_code == 201

        proactive_res = client.post(
            "/api/v1/finance/subscriptions/proactive-alerts?hours_before=48"
        )
        assert proactive_res.status_code == 200

        # 5. Cooling-Off Vault & Anti-Bypass
        vault_res = client.post(
            "/api/v1/finance/vault",
            json={
                "title": "USB-C Logic Analyzer",
                "price": 2800.0,
                "researched": False,
            },
        )
        assert vault_res.status_code == 201
        item_id = vault_res.json()["item_id"]

        # Premature unlock must return 403 Forbidden
        unlock_res = client.post(f"/api/v1/finance/vault/{item_id}/unlock")
        assert unlock_res.status_code == 403
        assert "Bypass prevented" in unlock_res.json()["detail"]

        # 6. Payment Card with RA 10173 masking
        card_res = client.post(
            "/api/v1/finance/cards",
            json={
                "cardholder_name": "Lyra",
                "card_number": "4111-2222-3333-4444",
                "card_type": "debit",
                "bank": "MariBank",
            },
        )
        assert card_res.status_code == 201
        assert card_res.json()["card_number"] == "****-****-****-4444"

        # 7. Weekly Spending Variance
        var_res = client.get("/api/v1/finance/variance/weekly")
        assert var_res.status_code == 200
        assert "variance_percentage" in var_res.json()

        # 8. Encrypted Backup Export & Import
        export_res = client.post(
            "/api/v1/finance/backup/export", json={"passphrase": "super-strong-pass"}
        )
        assert export_res.status_code == 200
        encrypted_backup = export_res.json()
        assert "ciphertext" in encrypted_backup

        import_res = client.post(
            "/api/v1/finance/backup/import",
            json={"backup": encrypted_backup, "passphrase": "super-strong-pass"},
        )
        assert import_res.status_code == 200
        assert import_res.json()["status"] == "success"


def test_get_transaction_oversized_integer_string_guard(tmp_path: Path) -> None:
    api_key = "test-finance-secret-key"
    app = create_app(db_path=tmp_path / "whisker_core.db", api_key=api_key)
    with TestClient(app, headers={"Authorization": f"Bearer {api_key}"}) as client:
        # 4,500 digits of '9' would exceed Python's 4300-digit string conversion limit
        oversized_id = "9" * 4500
        res = client.get(f"/api/v1/finance/transactions/{oversized_id}")
        assert res.status_code == 404
        assert res.json()["detail"] == f"Transaction '{oversized_id}' not found"


def test_vault_intercept_price_validation_and_url_error(tmp_path: Path) -> None:
    api_key = "test-finance-secret-key"
    app = create_app(db_path=tmp_path / "whisker_core.db", api_key=api_key)
    with TestClient(app, headers={"Authorization": f"Bearer {api_key}"}) as client:
        # Invalid / non-finite price rejected by Pydantic validation (allow_inf_nan=False or bounds)
        res_inf = client.post(
            "/api/v1/finance/vault/intercept",
            json={"url": "https://shopee.ph/product/123/456", "price": "Infinity"},
        )
        assert res_inf.status_code == 422

        res_nan = client.post(
            "/api/v1/finance/vault/intercept",
            json={"url": "https://shopee.ph/product/123/456", "price": "NaN"},
        )
        assert res_nan.status_code == 422

        res_neg = client.post(
            "/api/v1/finance/vault/intercept",
            json={"url": "https://shopee.ph/product/123/456", "price": -50.0},
        )
        assert res_neg.status_code == 422

        res_huge = client.post(
            "/api/v1/finance/vault/intercept",
            json={"url": "https://shopee.ph/product/123/456", "price": 200_000_000.0},
        )
        assert res_huge.status_code == 422

        # Invalid URL scheme triggers ValueError in intercept_link, caught and mapped to 422
        res_bad_url = client.post(
            "/api/v1/finance/vault/intercept",
            json={"url": "ftp://shopee.ph/product/123/456", "price": 100.0},
        )
        assert res_bad_url.status_code == 422
        assert "Invalid ecommerce URL scheme" in res_bad_url.json()["detail"]


def test_parse_receipt_missing_numerical_value_422(tmp_path: Path) -> None:
    api_key = "test-finance-secret-key"
    app = create_app(db_path=tmp_path / "whisker_core.db", api_key=api_key)
    with TestClient(app, headers={"Authorization": f"Bearer {api_key}"}) as client:
        # Receipt text missing numerical price amounts
        res = client.post(
            "/api/v1/finance/receipts/parse",
            json={
                "email_text": "Thank you for shopping at Acme Store! Have a great day.",
                "subject": "Order Confirmation",
                "sender": "store@acme.com",
            },
        )
        assert res.status_code == 422
        assert "Could not extract transaction amount" in res.json()["detail"]


def test_finance_make_engine_strip_sqlite_scheme(tmp_path: Path) -> None:
    """Verify make_engine strips sqlite URI scheme and configures pragmas without spurious directories."""
    from sqlalchemy import text

    from src.finance.db import make_engine

    target_db = tmp_path / "sub_finance" / "test.db"
    uri = f"sqlite:///{target_db}"
    engine = make_engine(uri)
    assert not Path("sqlite:").exists()
    assert target_db.parent.exists()

    with engine.connect() as conn:
        fk = conn.execute(text("PRAGMA foreign_keys;")).scalar()
        jm = conn.execute(text("PRAGMA journal_mode;")).scalar()
        bt = conn.execute(text("PRAGMA busy_timeout;")).scalar()
        assert fk == 1
        assert str(jm).lower() == "wal"
        assert bt == 5000
    engine.dispose()
