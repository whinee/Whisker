"""Daily scan for per-client Restic repos that reached the 6-month mark.

A repo is a candidate when its most recent activity is at least 180 days old. Activity is
the newest snapshot, or the engagement completion date when the caller supplies one,
whichever is later. Each candidate becomes one client review card through the existing
``POST /api/v1/work/client-reviews`` endpoint. Card bodies hold only the repo slug, the
snapshot dates, the snapshot count, and an editable contract note. No client PII.

Pure functions build candidates, payloads, and provisioning commands. Only ``run_scan``,
``restic_snapshot_times``, and ``main`` touch the network or run subprocesses.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import urllib.request
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from .purge import validate_repo_slug

REVIEW_AFTER = timedelta(days=180)
CARD_TITLE_TEMPLATE = "Review client repo {repo} (6-month mark)"
DEFAULT_CONTRACT_NOTE = "Contract status: unknown. Edit before review."
REVIEW_PATH = "/api/v1/work/client-reviews"
RESTIC_TIMEOUT_SECONDS = 300
API_TIMEOUT_SECONDS = 30

# Restic writes nanosecond fractions. Python's fromisoformat takes at most microseconds.
_EXTRA_FRACTION = re.compile(r"(\.\d{6})\d+")


@dataclass(frozen=True)
class ReviewCandidate:
    """One repo at the 6-month mark. Holds no client identity beyond the repo slug."""

    repo_name: str
    first_snapshot_at: datetime
    last_snapshot_at: datetime
    snapshot_count: int


def parse_restic_time(value: str) -> datetime:
    """Parse a restic snapshot timestamp such as ``2026-01-02T03:04:05.123456789+08:00``."""
    text = _EXTRA_FRACTION.sub(r"\1", value.strip()).replace("Z", "+00:00")
    parsed = datetime.fromisoformat(text)
    if parsed.tzinfo is None:
        raise ValueError(f"Timestamp '{value}' has no timezone offset")
    return parsed.astimezone(UTC)


def find_review_candidates(
    snapshots: Mapping[str, Sequence[datetime]],
    now: datetime,
    completed_at: Mapping[str, datetime] | None = None,
) -> list[ReviewCandidate]:
    """Return repos whose newest activity is at least 180 days before ``now``.

    Repos with no snapshots are skipped because the card needs snapshot dates.
    ``completed_at`` values and ``now`` must be timezone-aware.
    """
    completed = completed_at or {}
    candidates: list[ReviewCandidate] = []
    for repo in sorted(snapshots):
        validate_repo_slug(repo)
        times = sorted(snapshots[repo])
        if not times:
            continue
        reference = times[-1]
        if repo in completed:
            reference = max(reference, completed[repo])
        if now - reference < REVIEW_AFTER:
            continue
        candidates.append(
            ReviewCandidate(
                repo_name=repo,
                first_snapshot_at=times[0],
                last_snapshot_at=times[-1],
                snapshot_count=len(times),
            )
        )
    return candidates


def pending_candidates(
    candidates: Iterable[ReviewCandidate], open_repo_names: Iterable[str]
) -> list[ReviewCandidate]:
    """Drop repos that already have an open review card, so a daily run does not duplicate."""
    open_names = set(open_repo_names)
    return [c for c in candidates if c.repo_name not in open_names]


def card_title(repo_name: str) -> str:
    return CARD_TITLE_TEMPLATE.format(repo=repo_name)


def card_payload(
    candidate: ReviewCandidate,
    contract_note: str = DEFAULT_CONTRACT_NOTE,
    title: str | None = None,
) -> dict[str, Any]:
    """Build the ``ClientReviewCreate`` body. The endpoint rejects any extra field."""
    return {
        "title": title if title is not None else card_title(candidate.repo_name),
        "repo_name": candidate.repo_name,
        "first_snapshot_at": candidate.first_snapshot_at.isoformat(),
        "last_snapshot_at": candidate.last_snapshot_at.isoformat(),
        "snapshot_count": candidate.snapshot_count,
        "contract_notes": contract_note,
    }


def plan_client_repo(
    repo_name: str,
    repo_base: str,
    key_path: str,
    store_key_argv: Sequence[str],
) -> tuple[tuple[str, ...], ...]:
    """Return the argv lists that provision one client repo. Nothing is executed.

    Order: create a random 32-byte key file, store the key with the operator's command
    (``store_key_argv`` gets the repo name and key path appended), initialize the restic
    repo at ``<repo_base>/<repo_name>``, then delete the local key file. The local file
    goes only after init succeeds, so a failed init leaves the key available for retry.
    """
    validate_repo_slug(repo_name)
    if not key_path.startswith("/"):
        raise ValueError("key_path must be absolute")
    if not store_key_argv:
        raise ValueError("store_key_argv must name the key store command")
    repo_url = f"{repo_base.rstrip('/')}/{repo_name}"
    return (
        ("openssl", "rand", "-base64", "-out", key_path, "32"),
        (*store_key_argv, repo_name, key_path),
        ("restic", "-r", repo_url, "--password-file", key_path, "init"),
        ("rm", "-f", key_path),
    )


def run_scan(
    *,
    repo_names: Iterable[str],
    list_snapshots: Callable[[str], Sequence[datetime]],
    open_repo_names: Iterable[str],
    post_card: Callable[[dict[str, Any]], None],
    now: datetime,
    completed_at: Mapping[str, datetime] | None = None,
) -> list[str]:
    """Create one card per repo at the 6-month mark. Return the card titles created.

    Re-running is safe: repos listed in ``open_repo_names`` are skipped. A failed post
    stops the run, and the next run picks up the remaining repos.
    """
    snapshots = {repo: list_snapshots(repo) for repo in repo_names}
    candidates = pending_candidates(
        find_review_candidates(snapshots, now, completed_at), open_repo_names
    )
    titles: list[str] = []
    for candidate in candidates:
        payload = card_payload(candidate)
        post_card(payload)
        titles.append(payload["title"])
    return titles


def restic_snapshot_times(
    repo_base: str, repo_name: str, password_file: str
) -> list[datetime]:
    """Read snapshot times from one restic repo. Raises on restic failure."""
    validate_repo_slug(repo_name)
    url = f"{repo_base.rstrip('/')}/{repo_name}"
    proc = subprocess.run(
        ["restic", "-r", url, "--password-file", password_file, "snapshots", "--json"],
        check=True,
        capture_output=True,
        text=True,
        timeout=RESTIC_TIMEOUT_SECONDS,
    )
    return [parse_restic_time(s["time"]) for s in json.loads(proc.stdout or "[]")]


def _api(base: str, token: str, method: str, path: str, body: Any = None) -> Any:
    data = json.dumps(body).encode() if body is not None else None
    request = urllib.request.Request(
        f"{base.rstrip('/')}{path}",
        method=method,
        data=data,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        },
    )
    with urllib.request.urlopen(request, timeout=API_TIMEOUT_SECONDS) as resp:
        return json.loads(resp.read())


def main(argv: Sequence[str] | None = None) -> int:
    """Run the scan. Env: WHISKER_API_BASE_URL, WHISKER_API_KEY, WHISKER_RESTIC_REPO_BASE,
    WHISKER_RESTIC_PASSWORD_FILE. Positional args are the client repo slugs to check."""
    repo_names = list(sys.argv[1:] if argv is None else argv)
    env = os.environ
    base = env.get("WHISKER_API_BASE_URL", "").strip()
    token = env.get("WHISKER_API_KEY", "").strip()
    repo_base = env.get("WHISKER_RESTIC_REPO_BASE", "").strip()
    password_file = env.get("WHISKER_RESTIC_PASSWORD_FILE", "").strip()
    if not (base and token and repo_base and password_file):
        print(
            "Set WHISKER_API_BASE_URL, WHISKER_API_KEY, WHISKER_RESTIC_REPO_BASE, "
            "and WHISKER_RESTIC_PASSWORD_FILE.",
            file=sys.stderr,
        )
        return 2

    open_cards = _api(base, token, "GET", f"{REVIEW_PATH}?status_filter=open")
    open_repos = [card["repo_name"] for card in open_cards]

    def post_card(payload: dict[str, Any]) -> None:
        _api(base, token, "POST", REVIEW_PATH, payload)

    now = datetime.now(UTC)
    titles = run_scan(
        repo_names=repo_names,
        list_snapshots=lambda repo: restic_snapshot_times(
            repo_base, repo, password_file
        ),
        open_repo_names=open_repos,
        post_card=post_card,
        now=now,
    )
    for title in titles:
        print(title)
    return 0
