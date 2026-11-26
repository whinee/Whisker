"""Tests for the 6-month client repo scan and repo provisioning. Fixture data only."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest

from whisker.core.client_review_scan import (
    ReviewCandidate,
    card_payload,
    card_title,
    find_review_candidates,
    parse_restic_time,
    pending_candidates,
    plan_client_repo,
    run_scan,
)

NOW = datetime(2026, 11, 18, tzinfo=UTC)
OLD = NOW - timedelta(days=200)
RECENT = NOW - timedelta(days=30)


def test_parse_restic_time_truncates_nanoseconds_and_normalizes_utc() -> None:
    parsed = parse_restic_time("2026-01-02T03:04:05.123456789+08:00")
    assert parsed == datetime(2026, 1, 1, 19, 4, 5, 123456, tzinfo=UTC)


def test_parse_restic_time_rejects_naive_timestamp() -> None:
    with pytest.raises(ValueError):
        parse_restic_time("2026-01-02T03:04:05")


def test_candidate_at_exactly_180_days_is_included() -> None:
    edge = NOW - timedelta(days=180)
    found = find_review_candidates({"repo-a": [edge]}, NOW)
    assert [c.repo_name for c in found] == ["repo-a"]


def test_candidate_one_second_short_of_180_days_is_excluded() -> None:
    almost = NOW - timedelta(days=180) + timedelta(seconds=1)
    assert find_review_candidates({"repo-a": [almost]}, NOW) == []


def test_recent_snapshot_keeps_repo_out_even_with_old_earlier_snapshots() -> None:
    snaps = {"repo-b": [OLD, RECENT]}
    assert find_review_candidates(snaps, NOW) == []


def test_candidate_uses_newest_snapshot_and_counts_all() -> None:
    first = NOW - timedelta(days=400)
    snaps = {"repo-c": [OLD, first, OLD + timedelta(days=5)]}
    (cand,) = find_review_candidates(snaps, NOW)
    assert cand == ReviewCandidate(
        repo_name="repo-c",
        first_snapshot_at=first,
        last_snapshot_at=OLD + timedelta(days=5),
        snapshot_count=3,
    )


def test_recent_completion_date_keeps_repo_out() -> None:
    snaps = {"repo-d": [OLD]}
    completed = {"repo-d": RECENT}
    assert find_review_candidates(snaps, NOW, completed) == []


def test_old_completion_date_alone_does_not_hide_stale_snapshot() -> None:
    snaps = {"repo-e": [OLD]}
    completed = {"repo-e": OLD}
    assert len(find_review_candidates(snaps, NOW, completed)) == 1


def test_repo_without_snapshots_is_skipped() -> None:
    assert find_review_candidates({"repo-f": []}, NOW) == []


def test_invalid_repo_slug_is_rejected() -> None:
    with pytest.raises(ValueError):
        find_review_candidates({"../escape": [OLD]}, NOW)


def test_pending_candidates_skips_repos_with_open_cards() -> None:
    cands = find_review_candidates({"repo-a": [OLD], "repo-b": [OLD]}, NOW)
    remaining = pending_candidates(cands, ["repo-a"])
    assert [c.repo_name for c in remaining] == ["repo-b"]


def test_card_title_format() -> None:
    assert card_title("repo-a") == "Review client repo repo-a (6-month mark)"


def test_card_payload_contains_only_allowed_fields() -> None:
    cand = ReviewCandidate("repo-a", OLD, OLD + timedelta(days=9), 4)
    payload = card_payload(cand)
    # The title follows 'Review client repo <repo-name> (6-month mark)'; the spec permits repo slugs but strictly forbids client PII.
    assert set(payload) == {
        "title",
        "repo_name",
        "first_snapshot_at",
        "last_snapshot_at",
        "snapshot_count",
        "contract_notes",
    }
    assert payload["title"] == "Review client repo repo-a (6-month mark)"
    assert payload["snapshot_count"] == 4
    assert payload["contract_notes"].startswith("Contract status:")


def test_run_scan_posts_one_card_per_match_and_is_idempotent() -> None:
    snapshots: dict[str, list[datetime]] = {
        "repo-old": [OLD],
        "repo-new": [RECENT],
        "repo-open": [OLD],
    }
    posted: list[dict[str, Any]] = []

    def run(open_repos: list[str]) -> list[str]:
        return run_scan(
            repo_names=list(snapshots),
            list_snapshots=lambda repo: snapshots[repo],
            open_repo_names=open_repos,
            post_card=posted.append,
            now=NOW,
        )

    titles = run(open_repos=["repo-open"])
    assert titles == ["Review client repo repo-old (6-month mark)"]
    assert [p["repo_name"] for p in posted] == ["repo-old"]
    assert [p["title"] for p in posted] == [
        "Review client repo repo-old (6-month mark)"
    ]

    # A second run that sees the created card as open posts nothing new.
    assert run(open_repos=["repo-open", "repo-old"]) == []
    assert len(posted) == 1


def test_scan_creates_titled_card_and_persists_title(tmp_path: Path) -> None:
    from whisker.core import Database
    from whisker.core.models import ClientReviewCard

    db = Database(tmp_path / "scan_test.db")
    try:
        snapshots: dict[str, list[datetime]] = {"client-alpha": [OLD]}
        posted_cards: list[ClientReviewCard] = []

        def post_card(payload: dict[str, Any]) -> None:
            card = ClientReviewCard(**payload)
            created = asyncio.run(db.create_client_review_card(card))
            posted_cards.append(created)

        titles = run_scan(
            repo_names=["client-alpha"],
            list_snapshots=lambda r: snapshots[r],
            open_repo_names=[],
            post_card=post_card,
            now=NOW,
        )

        assert titles == ["Review client repo client-alpha (6-month mark)"]
        assert len(posted_cards) == 1
        card_id = posted_cards[0].review_id

        # Verify title persists on retrieval
        fetched = asyncio.run(db.get_client_review_card(card_id))
        assert fetched is not None
        assert fetched.title == "Review client repo client-alpha (6-month mark)"
        assert fetched.repo_name == "client-alpha"

        # Verify title persists in list query
        all_cards = asyncio.run(db.list_client_review_cards())
        assert len(all_cards) == 1
        assert all_cards[0].title == "Review client repo client-alpha (6-month mark)"
    finally:
        asyncio.run(db.close())


def test_plan_client_repo_returns_ordered_commands_without_running(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail(*_: object, **__: object) -> None:
        raise AssertionError("plan_client_repo must not execute commands")

    monkeypatch.setattr("subprocess.run", fail)
    plan = plan_client_repo(
        repo_name="client-x",
        repo_base="sftp:user@host:/restic/",
        key_path="/run/tmp/client-x.key",
        store_key_argv=("vw-store-key",),
    )
    assert plan == (
        ("openssl", "rand", "-base64", "-out", "/run/tmp/client-x.key", "32"),
        ("vw-store-key", "client-x", "/run/tmp/client-x.key"),
        (
            "restic",
            "-r",
            "sftp:user@host:/restic/client-x",
            "--password-file",
            "/run/tmp/client-x.key",
            "init",
        ),
        ("rm", "-f", "/run/tmp/client-x.key"),
    )


def test_plan_client_repo_rejects_relative_key_path_and_bad_slug() -> None:
    with pytest.raises(ValueError):
        plan_client_repo("client-x", "sftp:h:/r", "relative.key", ("store",))
    with pytest.raises(ValueError):
        plan_client_repo("Bad Slug", "sftp:h:/r", "/tmp/k", ("store",))
    with pytest.raises(ValueError):
        plan_client_repo("client-x", "sftp:h:/r", "/tmp/k", ())
