"""Deterministic sync engine: Git detection, Syncthing plan, conflicts, re-indexing."""

from __future__ import annotations

from .conflicts import (
    ConflictCard,
    TriageCard,
    TriagePlan,
    build_triage_card,
    conflict_path,
    handle_conflict,
    rename_conflict,
    resolve_triage,
    send_ntfy,
)
from .gitdetect import build_stignore_rules, find_git_repos, write_stignore
from .hub import FolderSpec, Topology, plan_devices
from .notes import NoteSyncAdapter, SyncResult, hibi_to_wikilinks, wikilinks_to_hibi
from .reindex import ReindexTracker, chunk_hash, split_chunks
from .routes import router as sync_router

__all__ = [
    "ConflictCard",
    "FolderSpec",
    "NoteSyncAdapter",
    "ReindexTracker",
    "SyncResult",
    "Topology",
    "TriageCard",
    "TriagePlan",
    "build_stignore_rules",
    "build_triage_card",
    "chunk_hash",
    "conflict_path",
    "find_git_repos",
    "handle_conflict",
    "hibi_to_wikilinks",
    "plan_devices",
    "rename_conflict",
    "resolve_triage",
    "send_ntfy",
    "split_chunks",
    "sync_router",
    "wikilinks_to_hibi",
    "write_stignore",
]
