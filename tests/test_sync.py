"""Unit tests for the deterministic sync engine (src/sync)."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from typing import Self

import pytest

from whisker.sync import (
    ConflictCard,
    FolderSpec,
    ReindexTracker,
    Topology,
    TriageCard,
    build_triage_card,
    conflict_path,
    find_git_repos,
    handle_conflict,
    plan_devices,
    rename_conflict,
    resolve_triage,
    send_ntfy,
    split_chunks,
    write_stignore,
)
from whisker.sync.conflicts import build_ntfy_request
from whisker.sync.gitdetect import (
    MANAGED_BEGIN,
    MANAGED_END,
    build_stignore_rules,
    merge_managed_block,
)

NOW = datetime(2026, 11, 17, 12, 30, 5, tzinfo=UTC)


def _make_repo(path: Path) -> Path:
    (path / ".git").mkdir(parents=True)
    return path


# --- Git auto-detection -----------------------------------------------------


def test_find_git_repos_detects_nested_and_skips_inside_repo(tmp_path: Path) -> None:
    repo = _make_repo(tmp_path / "code" / "alpha")
    _make_repo(repo / "vendor" / "beta")  # nested, covered by alpha's rule
    _make_repo(tmp_path / "notes" / "gamma")
    (tmp_path / "plain").mkdir()

    found = find_git_repos(tmp_path)

    assert found == sorted(
        [
            (tmp_path / "code" / "alpha").resolve(),
            (tmp_path / "notes" / "gamma").resolve(),
        ]
    )


def test_find_git_repos_accepts_git_file_worktree(tmp_path: Path) -> None:
    wt = tmp_path / "wt"
    wt.mkdir()
    (wt / ".git").write_text("gitdir: /elsewhere\n", encoding="utf-8")

    assert find_git_repos(tmp_path) == [wt.resolve()]


def test_find_git_repos_skips_venv_trees(tmp_path: Path) -> None:
    _make_repo(tmp_path / ".venv" / "lib" / "pkg")

    assert find_git_repos(tmp_path) == []


# --- .stignore generation ---------------------------------------------------


def test_stignore_rules_exclude_every_repo_and_cache_dir(tmp_path: Path) -> None:
    _make_repo(tmp_path / "code" / "alpha")
    _make_repo(tmp_path / "notes")

    rules = build_stignore_rules(tmp_path)

    assert "/code/alpha" in rules
    assert "/notes" in rules
    for name in (".venv", "node_modules", "__pycache__", ".pytest_cache"):
        assert f"**/{name}" in rules


def test_stignore_root_repo_excludes_whole_tree(tmp_path: Path) -> None:
    _make_repo(tmp_path)

    assert build_stignore_rules(tmp_path)[0] == "*"


def test_write_stignore_creates_managed_block(tmp_path: Path) -> None:
    _make_repo(tmp_path / "alpha")

    target = write_stignore(tmp_path)

    text = target.read_text(encoding="utf-8")
    assert text.startswith(MANAGED_BEGIN)
    assert "/alpha" in text
    assert text.rstrip().endswith(MANAGED_END)


def test_write_stignore_preserves_hand_written_rules(tmp_path: Path) -> None:
    _make_repo(tmp_path / "alpha")
    (tmp_path / ".stignore").write_text("my-custom-rule\n", encoding="utf-8")

    write_stignore(tmp_path)
    write_stignore(tmp_path)  # idempotent regeneration

    text = (tmp_path / ".stignore").read_text(encoding="utf-8")
    assert text.startswith("my-custom-rule\n")
    assert text.count(MANAGED_BEGIN) == 1
    assert text.count(MANAGED_END) == 1


def test_merge_managed_block_replaces_only_managed_section() -> None:
    existing = f"keep-me\n{MANAGED_BEGIN}\nold\n{MANAGED_END}\ntail-rule\n"

    merged = merge_managed_block(existing, ["new"])

    assert merged == f"keep-me\n{MANAGED_BEGIN}\nnew\n{MANAGED_END}\ntail-rule\n"


# --- Conflict renaming ------------------------------------------------------


def test_conflict_path_format() -> None:
    path = conflict_path(Path("/data/Notes/plan.md"), "laptop", NOW)

    assert path == Path("/data/Notes/plan.conflict-laptop-20261117T123005Z.md")


def test_conflict_path_handles_no_extension() -> None:
    path = conflict_path(Path("/data/README"), "phone", NOW)

    assert path.name == "README.conflict-phone-20261117T123005Z"


def test_conflict_path_rejects_naive_datetime() -> None:
    with pytest.raises(ValueError):
        conflict_path(Path("a.md"), "h", datetime(2026, 1, 1))


def test_rename_conflict_moves_copy_and_keeps_original(tmp_path: Path) -> None:
    original = tmp_path / "plan.md"
    original.write_text("204 version", encoding="utf-8")
    copy = tmp_path / "plan.md.sync"
    copy.write_text("200 version", encoding="utf-8")

    renamed = rename_conflict(copy, "laptop", NOW)

    assert renamed.name == "plan.md.conflict-laptop-20261117T123005Z.sync"
    assert not copy.exists()
    assert original.read_text(encoding="utf-8") == "204 version"
    assert renamed.read_text(encoding="utf-8") == "200 version"


def test_rename_conflict_refuses_to_overwrite(tmp_path: Path) -> None:
    copy = tmp_path / "plan.md"
    copy.write_text("a", encoding="utf-8")
    collision = conflict_path(copy, "laptop", NOW)
    collision.write_text("existing", encoding="utf-8")

    with pytest.raises(FileExistsError):
        rename_conflict(copy, "laptop", NOW)
    assert collision.read_text(encoding="utf-8") == "existing"


# --- ntfy alert -------------------------------------------------------------


def test_ntfy_request_shape() -> None:
    req = build_ntfy_request("https://ntfy.example/", "whisker", "Conflict", "plan.md")

    assert req.full_url == "https://ntfy.example/whisker"
    assert req.get_method() == "POST"
    assert req.headers["Title"] == "Conflict"


def test_ntfy_rejects_non_http_scheme() -> None:
    with pytest.raises(ValueError):
        build_ntfy_request("file:///etc", "t", "x", "y")


def test_send_ntfy_uses_injected_opener() -> None:
    calls: list[str] = []

    class _Ctx:
        def __enter__(self) -> Self:
            return self

        def __exit__(self, *exc: object) -> None:
            return None

    def fake_open(request: object, timeout: int) -> _Ctx:
        calls.append(request.full_url)  # type: ignore[attr-defined]
        return _Ctx()

    send_ntfy("https://ntfy.example", "whisker", "Conflict", "msg", opener=fake_open)

    assert calls == ["https://ntfy.example/whisker"]


# --- Triage cards -----------------------------------------------------------


def _card(tmp_path: Path) -> dict[str, object]:
    original = tmp_path / "plan.md"
    conflict = tmp_path / "plan.conflict-200-20261117T123005Z.md"
    return build_triage_card(original, conflict, ("204", "200"))


def test_triage_card_has_three_actions(tmp_path: Path) -> None:
    card = _card(tmp_path)

    labels = [a["label"] for a in card["actions"]]  # type: ignore[index, union-attr]
    assert labels == ["Keep 204", "Keep 200", "Merge with AI"]


def test_triage_card_id_is_stable(tmp_path: Path) -> None:
    assert _card(tmp_path)["card_id"] == _card(tmp_path)["card_id"]


def test_resolve_keep_204_discards_conflict(tmp_path: Path) -> None:
    card = _card(tmp_path)

    plan = resolve_triage(card, "keep:204")

    assert plan.keep == tmp_path / "plan.md"
    assert plan.discard == tmp_path / "plan.conflict-200-20261117T123005Z.md"
    assert plan.merge_inputs == ()


def test_resolve_keep_200_discards_original(tmp_path: Path) -> None:
    card = _card(tmp_path)

    plan = resolve_triage(card, "keep:200")

    assert plan.keep == tmp_path / "plan.conflict-200-20261117T123005Z.md"
    assert plan.discard == tmp_path / "plan.md"


def test_resolve_merge_with_ai_keeps_both_inputs(tmp_path: Path) -> None:
    card = _card(tmp_path)

    plan = resolve_triage(card, "merge_ai")

    assert plan.keep is None
    assert plan.discard is None
    assert len(plan.merge_inputs) == 2


def test_card_model_resolves_keep_204_keep_200_and_merge_with_ai(
    tmp_path: Path,
) -> None:
    """Confirm Keep 204, Keep 200, and Merge with AI each resolve correctly on the card model."""
    card = build_triage_card(
        tmp_path / "plan.md",
        tmp_path / "plan.conflict-200-20261117T123005Z.md",
        ("204", "200"),
    )
    assert isinstance(card, TriageCard)
    assert isinstance(card, ConflictCard)
    assert card.card_id == card["card_id"]
    assert card.original == tmp_path / "plan.md"
    assert card.conflict == tmp_path / "plan.conflict-200-20261117T123005Z.md"
    assert card.hosts == ["204", "200"]

    # 1. Keep 204 resolves on card model and via resolve_triage
    plan_204_method = card.resolve("Keep 204")
    plan_204_func = resolve_triage(card, "Keep 204")
    assert plan_204_method == plan_204_func
    assert plan_204_method.keep == tmp_path / "plan.md"
    assert plan_204_method.discard == tmp_path / "plan.conflict-200-20261117T123005Z.md"
    assert plan_204_method.merge_inputs == ()

    # 2. Keep 200 resolves on card model and via resolve_triage
    plan_200_method = card.resolve("Keep 200")
    plan_200_func = resolve_triage(card, "Keep 200")
    assert plan_200_method == plan_200_func
    assert plan_200_method.keep == tmp_path / "plan.conflict-200-20261117T123005Z.md"
    assert plan_200_method.discard == tmp_path / "plan.md"
    assert plan_200_method.merge_inputs == ()

    # 3. Merge with AI resolves on card model and via resolve_triage
    plan_ai_method = card.resolve("Merge with AI")
    plan_ai_func = resolve_triage(card, "Merge with AI")
    assert plan_ai_method == plan_ai_func
    assert plan_ai_method.keep is None
    assert plan_ai_method.discard is None
    assert plan_ai_method.merge_inputs == (
        tmp_path / "plan.md",
        tmp_path / "plan.conflict-200-20261117T123005Z.md",
    )


def test_triage_card_defaults_to_204_200_actions(tmp_path: Path) -> None:
    card = build_triage_card(tmp_path / "plan.md", tmp_path / "plan.conflict-200-x.md")

    labels = [a["label"] for a in card["actions"]]  # type: ignore[index, union-attr]
    assert labels == ["Keep 204", "Keep 200", "Merge with AI"]


def test_triage_card_carries_unified_diff(tmp_path: Path) -> None:
    original = tmp_path / "plan.md"
    conflict = tmp_path / "plan.conflict-200-x.md"
    original.write_text("alpha\n", encoding="utf-8")
    conflict.write_text("beta\n", encoding="utf-8")

    diff = build_triage_card(original, conflict)["diff"]

    assert any(line == "-alpha\n" for line in diff)  # type: ignore[union-attr]
    assert any(line == "+beta\n" for line in diff)  # type: ignore[union-attr]


def test_triage_card_diff_empty_for_binary_copy(tmp_path: Path) -> None:
    original = tmp_path / "pic.bin"
    conflict = tmp_path / "pic.conflict-200-x.bin"
    original.write_bytes(b"\xff\xfe\x00")
    conflict.write_bytes(b"\xff\xfe\x01")

    assert build_triage_card(original, conflict)["diff"] == []


def test_handle_conflict_renames_copy_and_alerts_ntfy(tmp_path: Path) -> None:
    original = tmp_path / "plan.md"
    original.write_text("204 version", encoding="utf-8")
    copy = tmp_path / "plan.md.sync"
    copy.write_text("200 version", encoding="utf-8")
    calls: list[str] = []

    class _Ctx:
        def __enter__(self) -> Self:
            return self

        def __exit__(self, *exc: object) -> None:
            return None

    def fake_open(request: object, timeout: int) -> _Ctx:
        calls.append(request.full_url)  # type: ignore[attr-defined]
        return _Ctx()

    card = handle_conflict(
        original,
        copy,
        "200",
        NOW,
        ntfy_base_url="https://ntfy.example",
        opener=fake_open,
    )

    renamed = tmp_path / "plan.md.conflict-200-20261117T123005Z.sync"
    assert card["conflict"] == str(renamed)
    assert original.read_text(encoding="utf-8") == "204 version"
    assert renamed.read_text(encoding="utf-8") == "200 version"
    assert calls == ["https://ntfy.example/whisker-sync"]
    assert [a["label"] for a in card["actions"]] == [  # type: ignore[union-attr, index]
        "Keep 204",
        "Keep 200",
        "Merge with AI",
    ]


def test_handle_conflict_never_overwrites_existing_conflict(tmp_path: Path) -> None:
    original = tmp_path / "plan.md"
    original.write_text("204 version", encoding="utf-8")
    copy = tmp_path / "plan.md.sync"
    copy.write_text("new 200 version", encoding="utf-8")
    existing = tmp_path / "plan.md.conflict-200-20261117T123005Z.sync"
    existing.write_text("earlier conflict", encoding="utf-8")

    with pytest.raises(FileExistsError):
        handle_conflict(original, copy, "200", NOW)


def test_notes_adapter_bidirectional_sync(tmp_path: Path) -> None:
    """Verifies Hibi.garden and Obsidian Markdown two-way sync adapter (JDEX-010)."""
    from whisker.sync.notes import NoteSyncAdapter, hibi_to_wikilinks, wikilinks_to_hibi

    # Wikilink to Hibi conversion
    obsidian_text = "See [[Hardware Guide]] and [[Projects|My Projects]] here."
    hibi_expected = (
        "See [Hardware Guide](hardware-guide.md) and [My Projects](projects.md) here."
    )
    assert wikilinks_to_hibi(obsidian_text) == hibi_expected

    # Hibi to Wikilink conversion
    roundtrip = hibi_to_wikilinks(hibi_expected)
    assert (
        "[[hardware-guide|Hardware Guide]]" in roundtrip
        or "[[Hardware Guide]]" in roundtrip
    )

    # Two-way folder sync
    obsidian_vault = tmp_path / "obsidian"
    hibi_garden = tmp_path / "hibi"
    obsidian_vault.mkdir()
    hibi_garden.mkdir()

    # Create note in Obsidian
    (obsidian_vault / "note1.md").write_text(
        "---\ntitle: Note 1\n---\nHello [[Note 2]]", encoding="utf-8"
    )
    # Create note in Hibi
    (hibi_garden / "note2.md").write_text(
        "---\ntitle: Note 2\n---\nHello [Note 1](note-1.md)", encoding="utf-8"
    )

    adapter = NoteSyncAdapter(obsidian_vault, hibi_garden)
    res = adapter.sync()

    assert "note1.md" in res.copied_to_hibi
    assert "note2.md" in res.copied_to_obsidian
    assert (hibi_garden / "note1.md").exists()
    assert (obsidian_vault / "note2.md").exists()

    # Second sync without changes should report identical
    res2 = adapter.sync()
    assert "note1.md" in res2.identical or "note2.md" in res2.identical


def test_resolve_rejects_unknown_action_and_host(tmp_path: Path) -> None:
    card = _card(tmp_path)

    with pytest.raises(ValueError):
        resolve_triage(card, "delete_all")
    with pytest.raises(ValueError):
        resolve_triage(card, "keep:999")


# --- Hub-and-spoke plan -----------------------------------------------------


def test_hub_carries_all_folders_and_mobile_gets_hot_only() -> None:
    topo = Topology(hub="030", spokes=("204", "200", "205"), mobile=frozenset({"205"}))
    folders = [
        FolderSpec("p01d", "P01d", hot=True),
        FolderSpec("archive", "Archive"),
    ]

    plan = plan_devices(topo, folders)

    assert [f["id"] for f in plan["030"]] == ["p01d", "archive"]
    assert [f["id"] for f in plan["205"]] == ["p01d"]
    assert [f["id"] for f in plan["204"]] == ["p01d", "archive"]
    assert plan["204"][0]["devices"] == ["030"]


def test_topology_rejects_hub_as_spoke() -> None:
    with pytest.raises(ValueError):
        Topology(hub="030", spokes=("030",))


# --- Re-index tracker -------------------------------------------------------


def test_split_chunks_breaks_on_h2_and_h3() -> None:
    text = "intro\n## A\nbody a\n### A1\nbody a1\n## B\nbody b\n"

    chunks = split_chunks(text)

    assert len(chunks) == 4
    assert chunks[1].startswith("## A")
    assert chunks[2].startswith("### A1")


def test_tracker_queues_new_note_then_only_changed_notes() -> None:
    tracker = ReindexTracker()
    tracker.observe("a.md", "## One\nx\n")
    tracker.observe("b.md", "## Two\ny\n")

    assert tracker.drain() == ["a.md", "b.md"]

    tracker.observe("a.md", "## One\nx\n")  # unchanged
    assert tracker.drain() == []

    tracker.observe("a.md", "## One\nz\n")  # edited
    assert tracker.drain() == ["a.md"]


def test_tracker_reports_removed_chunk_hashes() -> None:
    tracker = ReindexTracker()
    tracker.observe("a.md", "## One\nx\n## Two\ny\n")

    removed = tracker.observe("a.md", "## One\nx\n")

    assert len(removed) == 1


def test_tracker_invalidate_queues_note() -> None:
    tracker = ReindexTracker()
    tracker.observe("a.md", "## One\nx\n")
    tracker.drain()

    tracker.invalidate("a.md")

    assert tracker.drain() == ["a.md"]


def test_tracker_scan_skips_cache_dirs(tmp_path: Path) -> None:
    (tmp_path / "n").mkdir()
    (tmp_path / "n" / "note.md").write_text("## H\nbody\n", encoding="utf-8")
    (tmp_path / ".venv").mkdir()
    (tmp_path / ".venv" / "readme.md").write_text("## x\n", encoding="utf-8")

    queued = ReindexTracker().scan(tmp_path)

    assert queued == ["n/note.md"]
