"""LIFE-03B gap tests: GCash blocking invariants, rounding rule boundaries, and fixture emails."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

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
)
from whisker.core import create_app

# ---------------------------------------------------------------------------
# 1. GCash Blocking and Rejection Tests (Fixture Emails Only, Never IMAP)
# ---------------------------------------------------------------------------

GCASH_FIXTURE_EMAILS = [
    # Fixture 1: GCash direct sender
    {
        "sender": "no-reply@gcash.com",
        "subject": "Payment Confirmation",
        "body": "Your payment of ₱450.00 to Merchant XYZ has been successfully processed.",
    },
    # Fixture 2: G-Xchange (Mynt) in subject
    {
        "sender": "service@notifications.ph",
        "subject": "G-Xchange Transaction Notice",
        "body": "You sent ₱1,200.00 to 09171234567 on 2026-11-18.",
    },
    # Fixture 3: GCash mention in email body
    {
        "sender": "billing@shopee.ph",
        "subject": "Order Paid Successfully",
        "body": "Thank you for your purchase. Paid ₱899.00 via GCash wallet linked account.",
    },
    # Fixture 4: Mynt brand mention
    {
        "sender": "alerts@mynt.xyz",
        "subject": "Account Activity",
        "body": "Your account transferred ₱300.00 to another user.",
    },
    # Fixture 5: Case-insensitive mixed mention in receipt details
    {
        "sender": "store@gadgets.ph",
        "subject": "Official Receipt #9921",
        "body": "Total: ₱5,400.00\nPayment Method: gcash qr checkout\nStatus: Completed",
    },
]


def test_gcash_strictly_blocked_and_never_parsed_across_all_fixtures() -> None:
    """Verifies GCash transactions are unconditionally rejected before parsing or balance deduction."""
    tracker = MariBankTracker(initial_balance=25000.0)
    scraper = EmailReceiptScraper(tracker=tracker)

    for fixture in GCASH_FIXTURE_EMAILS:
        with pytest.raises(
            GCashBlockedError, match="GCash transactions are blocked and banned"
        ):
            scraper.parse_receipt(
                email_text=fixture["body"],
                subject=fixture["subject"],
                sender=fixture["sender"],
                auto_deduct=True,
            )

    # Invariant: MariBank balance must remain 100% untouched
    assert tracker.get_balance() == 25000.0
    # Invariant: No transactions recorded
    assert len(tracker.list_transactions()) == 0


def test_gcash_check_violation_direct_patterns() -> None:
    """Directly tests the check_gcash_violation method against variations of GCash identifiers."""
    scraper = EmailReceiptScraper()

    variants = [
        ("gcash", "", ""),
        ("", "GCash Payment", ""),
        ("", "", "alerts@gcash.com"),
        ("Paid via G-Xchange", "", ""),
        ("Mynt digital services", "", ""),
        ("Transfer from GCash to bank", "", ""),
    ]

    for body, subj, sender in variants:
        with pytest.raises(GCashBlockedError):
            scraper.check_gcash_violation(body, subject=subj, sender=sender)


# ---------------------------------------------------------------------------
# 2. Rounding Rule Boundary Tests
# Rule: Rounded up to nearest whole day when remaining >= 12 hours,
#       else rounded up to next whole hour when remaining < 12 hours.
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("remaining_delta", "expected_rounded"),
    [
        # Boundary: Exactly 12 hours -> rounded up to 1 day
        (timedelta(hours=12), timedelta(days=1)),
        # Boundary: 12 hours and 1 second -> rounded up to 1 day
        (timedelta(hours=12, seconds=1), timedelta(days=1)),
        # Boundary: 23 hours, 59 minutes, 59 seconds -> rounded up to 1 day
        (timedelta(hours=23, minutes=59, seconds=59), timedelta(days=1)),
        # Boundary: Exactly 24 hours (1 day) -> 1 day
        (timedelta(days=1), timedelta(days=1)),
        # Boundary: 1 day and 1 second (24h 0m 1s >= 12h) -> rounded up to 2 days
        (timedelta(days=1, seconds=1), timedelta(days=2)),
        # Boundary: 1 day and 11 hours (35 hours >= 12h) -> rounded up to 2 days
        (timedelta(days=1, hours=11), timedelta(days=2)),
        # Boundary: 5 days and 13 hours -> rounded up to 6 days
        (timedelta(days=5, hours=13), timedelta(days=6)),
        # Sub-12h Boundary: 11 hours, 59 minutes, 59 seconds (< 12h) -> rounded up to 12 hours
        (timedelta(hours=11, minutes=59, seconds=59), timedelta(hours=12)),
        # Sub-12h Boundary: 11 hours exactly (< 12h) -> 11 hours
        (timedelta(hours=11), timedelta(hours=11)),
        # Sub-12h Boundary: 7 hours, 1 second (< 12h) -> rounded up to 8 hours
        (timedelta(hours=7, seconds=1), timedelta(hours=8)),
        # Sub-12h Boundary: 1 hour, 30 minutes (< 12h) -> rounded up to 2 hours
        (timedelta(hours=1, minutes=30), timedelta(hours=2)),
        # Sub-12h Boundary: 45 seconds (< 12h) -> rounded up to 1 hour
        (timedelta(seconds=45), timedelta(hours=1)),
        # Zero and negative boundaries
        (timedelta(seconds=0), timedelta(0)),
        (timedelta(seconds=-1), timedelta(0)),
        (timedelta(hours=-5), timedelta(0)),
    ],
)
def test_rounding_rule_exact_boundaries(
    remaining_delta: timedelta, expected_rounded: timedelta
) -> None:
    assert round_remaining_cooldown(remaining_delta) == expected_rounded


# ---------------------------------------------------------------------------
# 3. Cooling-Off Vault Price Proportionality & Anti-Bypass Invariants
# ---------------------------------------------------------------------------


def test_cooldown_calculation_proportional_scaling() -> None:
    """Verifies 9-day (unresearched) and 5-day (audited) base cooldowns and proportional price scaling."""
    # Under or equal to base reference price (₱1000)
    assert calculate_cooldown_duration(price=0.0, researched=False) == timedelta(days=9)
    assert calculate_cooldown_duration(price=500.0, researched=False) == timedelta(
        days=9
    )
    assert calculate_cooldown_duration(price=1000.0, researched=False) == timedelta(
        days=9
    )

    assert calculate_cooldown_duration(price=0.0, researched=True) == timedelta(days=5)
    assert calculate_cooldown_duration(price=500.0, researched=True) == timedelta(
        days=5
    )
    assert calculate_cooldown_duration(price=1000.0, researched=True) == timedelta(
        days=5
    )

    # Above base reference price: scale = 1.0 + (price - 1000) / 2000
    # Price 2000 -> scale = 1.0 + 1000 / 2000 = 1.5 -> 9 * 1.5 = 13.5 days; 5 * 1.5 = 7.5 days
    assert calculate_cooldown_duration(price=2000.0, researched=False) == timedelta(
        days=13.5
    )
    assert calculate_cooldown_duration(price=2000.0, researched=True) == timedelta(
        days=7.5
    )


def test_cooling_off_vault_anti_bypass_error(tmp_path: Path) -> None:
    """Verifies CoolingOffActiveError is raised on premature unlock attempts with remaining duration."""
    db_file = tmp_path / "gap_cooling_off.db"
    vault = CoolingOffVault(db_path=db_file)
    now = datetime(2026, 11, 18, 12, 0, tzinfo=UTC)

    item = vault.add_item(
        title="Wireless Mechanical Numpad",
        price=1500.0,
        currency="PHP",
        researched=False,
        now=now,
    )

    # Cooldown is 9 * (1 + 500/2000) = 9 * 1.25 = 11.25 days
    assert vault.is_cooling_off(item.item_id, now=now) is True

    # Attempt unlock 2 days in -> MUST raise CoolingOffActiveError
    two_days_later = now + timedelta(days=2)
    with pytest.raises(
        CoolingOffActiveError,
        match="Bypass prevented: Item 'Wireless Mechanical Numpad' is locked",
    ):
        vault.attempt_unlock(item.item_id, now=two_days_later)

    vault.close()


# ---------------------------------------------------------------------------
# 4. Subscription Alarm Fixture Detection Tests
# ---------------------------------------------------------------------------


def test_subscription_trial_fixtures_detection() -> None:
    """Verifies detection of free trials and automatic renewal notices from email fixtures."""
    manager = SubscriptionAlarmManager()

    trial_email = """
    Hi Lyra,
    Thanks for signing up for Hetzner Cloud Free Trial.
    Your trial period ends 2026-11-28.
    Unless cancelled, your monthly recurring charge of $20.00 USD will begin.
    Manage or cancel subscription at: https://console.hetzner.cloud/cancel-sub
    """
    sub = manager.detect_from_email(
        trial_email,
        subject="Hetzner Cloud: Free Trial Activated",
        sender="support@hetzner.com",
    )
    assert sub is not None
    assert sub.is_free_trial is True
    assert sub.cost == 20.0
    assert sub.currency == "USD"
    assert "cancel-sub" in sub.cancellation_url


# ---------------------------------------------------------------------------
# 5. Direct PATCH Anti-Bypass Guard Tests on /api/v1/work/tasks/{card_id}
# ---------------------------------------------------------------------------


def test_direct_patch_done_refused_on_locked_vault_task(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Verifies that attempting a direct PATCH to status='done' on a locked vault task returns 403 Forbidden."""
    vault_db = tmp_path / "vault.db"
    monkeypatch.setenv("WHISKER_COOLING_OFF_DB", str(vault_db))

    vault = CoolingOffVault(db_path=vault_db)
    now = datetime(2026, 11, 18, 12, 0, tzinfo=UTC)
    item = vault.add_item(
        title="OLED Monitor",
        price=12000.0,
        currency="PHP",
        researched=False,
        now=now,
    )
    kanban_card = item.to_kanban_card()
    vault.close()

    api_key = "test-anti-bypass-key"
    app = create_app(tmp_path / "whisker_test.db", api_key=api_key)

    with TestClient(app, headers={"Authorization": f"Bearer {api_key}"}) as client:
        # Create the task card in WhiskerWork
        create_res = client.post(
            "/api/v1/work/tasks",
            json={
                "title": kanban_card.title,
                "description": kanban_card.description,
                "status": "in_progress",
                "priority": kanban_card.priority,
                "assigned_tier": kanban_card.assigned_tier,
            },
        )
        assert create_res.status_code == 201
        card_id = create_res.json()["card_id"]

        # Attempt premature unlock via direct PATCH to 'done' -> MUST return 403 Forbidden
        patch_res = client.patch(
            f"/api/v1/work/tasks/{card_id}", json={"status": "done"}
        )
        assert patch_res.status_code == 403
        assert "Bypass prevented" in patch_res.json()["detail"]

        # Invariant: card status in database must NOT be changed to done
        get_res = client.get(f"/api/v1/work/tasks/{card_id}")
        assert get_res.status_code == 200
        assert get_res.json()["status"] == "in_progress"


def test_rejected_item_cannot_be_unlocked_after_cooldown(tmp_path: Path) -> None:
    vault = CoolingOffVault(db_path=tmp_path / "vault.db")
    now = datetime.now(UTC)
    item = vault.add_item("GPU", 500.0, now=now - timedelta(days=20))
    vault.reject_item(item.item_id, reason="too expensive")
    with pytest.raises(PermissionError):
        vault.attempt_unlock(item.item_id, now=now)
    assert vault.get_item(item.item_id).status == "rejected"
    vault.close()


def test_cooldown_rejects_non_finite_price() -> None:
    with pytest.raises(ValueError):
        calculate_cooldown_duration(float("nan"), researched=False)
    with pytest.raises(ValueError):
        calculate_cooldown_duration(float("inf"), researched=False)


def test_lifecycle_actions_are_audited(tmp_path: Path) -> None:
    from sqlalchemy import create_engine, text

    db_file = tmp_path / "audit.db"
    vault = CoolingOffVault(db_path=db_file)
    now = datetime.now(UTC)
    item = vault.add_item("Headphones", 300.0, now=now - timedelta(days=20))
    vault.attempt_unlock(item.item_id, now=now)
    vault.close()
    engine = create_engine(f"sqlite:///{db_file}")
    with engine.connect() as conn:
        actions = [
            r[0]
            for r in conn.execute(
                text("SELECT action FROM cooling_off_audit_log ORDER BY id")
            )
        ]
    engine.dispose()
    assert actions == ["add", "unlock"]
