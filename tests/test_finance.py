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

from src.finance.cooling_off import (
    CoolingOffActiveError,
    CoolingOffVault,
    calculate_cooldown_duration,
    round_remaining_cooldown,
)
from src.finance.receipt_scraper import (
    EmailReceiptScraper,
    GCashBlockedError,
    MariBankTracker,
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
    tx_vps = scraper.parse_receipt(vps_email, subject="DigitalFyre Service Invoice Receipt", sender="billing@digitalfyre.net")
    assert tx_vps.merchant == "Digitalfyre"
    assert tx_vps.amount == 6.00
    assert tx_vps.currency == "USD"
    assert tx_vps.category == "vps"

    pulsed_email = """
    Pulsed Media Seedbox Invoice Paid
    Amount: $15.00
    Thank you for your business.
    """
    tx_pulsed = scraper.parse_receipt(pulsed_email, subject="Invoice #4912 Paid - Pulsed Media")
    assert tx_pulsed.merchant == "Pulsed Media"
    assert tx_pulsed.amount == 15.00
    assert tx_pulsed.currency == "USD"
    assert tx_pulsed.category == "vps"


def test_gcash_explicit_blocking_and_rejection() -> None:
    tracker = MariBankTracker(initial_balance=1000.0)
    scraper = EmailReceiptScraper(tracker=tracker)

    # 1. GCash in sender
    with pytest.raises(GCashBlockedError, match="GCash transactions are blocked and banned"):
        scraper.parse_receipt("Payment confirmed ₱200", subject="Transaction", sender="no-reply@gcash.com")

    # 2. GCash in subject
    with pytest.raises(GCashBlockedError, match="GCash transactions are blocked and banned"):
        scraper.parse_receipt("You sent ₱500 to Juan", subject="GCash Money Sent", sender="alerts@domain.ph")

    # 3. GCash in email body
    with pytest.raises(GCashBlockedError, match="GCash transactions are blocked and banned"):
        scraper.parse_receipt("Transaction via G-Xchange (GCash) account completed. ₱100.00", subject="Receipt")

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
    sub = manager.detect_from_email(email_trial, subject="Your Free Trial has started!", sender="no-reply@vpsmonitor.example.com")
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
    sub2 = manager.detect_from_email(email_recurring, subject="Automatic renewal notice for domain.ph")
    assert sub2 is not None
    assert sub2.is_free_trial is False
    assert sub2.cost == 850.00
    assert sub2.currency == "PHP"
    assert "registrar.example.ph" in sub2.cancellation_url


def test_subscription_alarms_t72_t24_t2() -> None:
    dispatched_notifications: list[dict[str, Any]] = []

    def fake_ntfy_sender(base_url: str, topic: str, title: str, message: str) -> None:
        dispatched_notifications.append({
            "base_url": base_url,
            "topic": topic,
            "title": title,
            "message": message,
        })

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
    d_500 = calculate_cooldown_duration(price=500.0, researched=False, base_reference_price=1000.0)
    assert d_500 == timedelta(days=9)

    # When price exceeds reference price: proportional scaling
    d_expensive = calculate_cooldown_duration(price=3000.0, researched=False, base_reference_price=1000.0)
    # scale = 1.0 + (3000 - 1000) / 2000 = 2.0 -> 9 * 2.0 = 18 days
    assert d_expensive == timedelta(days=18)

    d_expensive_audited = calculate_cooldown_duration(price=3000.0, researched=True, base_reference_price=1000.0)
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
def test_round_remaining_cooldown_boundaries(remaining: timedelta, expected: timedelta) -> None:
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
def test_calculate_cooldown_duration_boundaries(price: float, researched: bool, expected: timedelta) -> None:
    assert calculate_cooldown_duration(price=price, researched=researched) == expected

    # Case 5: 11 hours 59 minutes (< 12 hours) -> rounded up to 12 hours
    assert round_remaining_cooldown(timedelta(hours=11, minutes=59)) == timedelta(hours=12)

    # Case 6: 4 hours 15 minutes (< 12 hours) -> rounded up to 5 hours
    assert round_remaining_cooldown(timedelta(hours=4, minutes=15)) == timedelta(hours=5)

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
    unlocked_audited = vault.attempt_unlock(item_audited.item_id, now=unlock_time_audited)
    assert unlocked_audited.status == "unlocked"
    assert unlocked_audited.unlocked_at is not None
    assert vault.is_cooling_off(item_audited.item_id, now=unlock_time_audited) is False

    # 3. Unresearched item still blocked at day 5
    with pytest.raises(CoolingOffActiveError, match="Bypass prevented"):
        vault.attempt_unlock(item_unresearched.item_id, now=unlock_time_audited)

    # 4. At day 9, unresearched item can be unlocked
    unlock_time_unresearched = start_time + timedelta(days=9, seconds=10)
    unlocked_unresearched = vault.attempt_unlock(item_unresearched.item_id, now=unlock_time_unresearched)
    assert unlocked_unresearched.status == "unlocked"

    # 5. Rejecting an impulse buy during cooling off
    item_to_cancel = vault.add_item(
        title="Unnecessary Novelty Gadget",
        price=450.0,
        now=start_time,
    )
    rejected = vault.reject_item(item_to_cancel.item_id, reason="Realized I do not need it")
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

