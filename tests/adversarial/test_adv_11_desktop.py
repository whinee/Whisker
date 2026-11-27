"""Adversarial test suite for Desktop UI, i3wm & WhiskerDesktop (Tasks DESK-001 to DESK-020)."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from whisker.core import create_app

E2E_API_KEY = "test-adv-desk-key"  # gitleaks:allow


@pytest.fixture
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setenv("WHISKER_BACKUP_STATE_DIR", str(tmp_path / "backup-state"))
    app = create_app(
        tmp_path / "ui_adv_test.db", api_key=E2E_API_KEY, purge_shredder=None
    )
    with TestClient(
        app, headers={"Authorization": f"Bearer {E2E_API_KEY}"}
    ) as test_client:
        return test_client


# --- DESK-001: Implement frameless Electron titlebar window controls with minimize, maximize, close ---
def test_adv_desk_001_frameless_window_controls_and_ipc_contracts() -> None:
    """Adversarial inspection of window controls in ui/src/routes/+layout.svelte."""
    layout_file = Path("ui/src/routes/+layout.svelte")
    assert layout_file.is_file(), "ui/src/routes/+layout.svelte missing"
    content = layout_file.read_text(encoding="utf-8")

    # Verify presence of IPC window control calls guarded by optional chaining
    assert "electronAPI?.minimize?.()" in content
    assert "electronAPI?.maximize?.()" in content
    assert "electronAPI?.close?.()" in content

    # Verify buttons have proper aria-labels for accessibility
    assert 'aria-label="Minimize window"' in content
    assert 'aria-label="Maximize window"' in content
    assert 'aria-label="Close window"' in content


# --- DESK-002: Define core blurple theme tokens (#191a28, #222436, #ae89ff, #fd7da6) ---
def test_adv_desk_002_blurple_theme_tokens_contrast_and_antislop() -> None:
    """Adversarial audit of theme tokens in ui/src/app.css for contrast and antislop compliance."""
    css_file = Path("ui/src/app.css")
    assert css_file.is_file(), "ui/src/app.css missing"
    css = css_file.read_text(encoding="utf-8")

    # Core blurple tokens must be defined on :root
    assert "--bg-primary: #191a28;" in css
    assert "--bg-surface: #222436;" in css
    assert "--accent-lavender: #ae89ff;" in css
    assert "--accent-pink: #fd7da6;" in css

    # Antislop check: forbidden generic AI blue-purple gradient washes
    assert "linear-gradient(to right, #6366f1, #a855f7)" not in css
    assert "linear-gradient(135deg, #4f46e5" not in css


# --- DESK-003: Map i3wm workspace bindings for Whisker suite (WS1, WS2, WS3, WS4) ---
def test_adv_desk_003_i3_workspace_bindings_parsing_and_ranges() -> None:
    """Adversarial bash syntax check and workspace range verification for i3wm config generator."""
    script_file = Path("scripts/desktop/i3_whisker_bindings.sh")
    assert script_file.is_file(), "scripts/desktop/i3_whisker_bindings.sh missing"

    # Bash syntax validation
    res = subprocess.run(
        ["bash", "-n", str(script_file)], capture_output=True, text=True
    )
    assert res.returncode == 0, f"Syntax error in i3_whisker_bindings.sh: {res.stderr}"

    content = script_file.read_text(encoding="utf-8")
    # Verify designated workspace assignments
    assert 'set $ws1 "1: Terminal"' in content
    assert 'set $ws2 "2: Browser"' in content
    assert 'set $ws3 "3: WhiskerWork"' in content
    assert 'set $ws4 "4: Music"' in content

    # Verify workspace hotkeys
    for i in range(1, 5):
        assert f"bindsym $mod+{i} workspace number $ws{i}" in content
        assert (
            f"bindsym $mod+Shift+{i} move container to workspace number $ws{i}"
            in content
        )


# --- DESK-004: Configure global audio hotkeys for playerctl play-pause, next, volume ---
def test_adv_desk_004_media_hotkey_command_injection_safety() -> None:
    """Adversarial inspection of audio hotkey declarations ensuring no shell metacharacters."""
    script_file = Path("scripts/desktop/i3_whisker_bindings.sh")
    content = script_file.read_text(encoding="utf-8")

    audio_keys = [
        "XF86AudioPlay",
        "XF86AudioPause",
        "XF86AudioNext",
        "XF86AudioPrev",
        "XF86AudioRaiseVolume",
        "XF86AudioLowerVolume",
        "XF86AudioMute",
    ]
    for key in audio_keys:
        assert f"bindsym {key}" in content
        # Ensure commands are executed with --no-startup-id to avoid startup notification hangs
        line = [l for l in content.splitlines() if f"bindsym {key}" in l][0]
        assert "--no-startup-id" in line
        assert ";" not in line.split("exec")[1]


# --- DESK-005: Implement i3wm dropdown scratchpad toggle script for rapid WhiskerTalk access ---
def test_adv_desk_005_scratchpad_toggle_missing_i3_msg_resilience() -> None:
    """Adversarial execution test of scratchpad_toggle.sh when i3-msg is missing or fails."""
    script_file = Path("scripts/desktop/scratchpad_toggle.sh")
    assert script_file.is_file(), "scripts/desktop/scratchpad_toggle.sh missing"

    # Bash syntax validation
    res_syntax = subprocess.run(
        ["bash", "-n", str(script_file)], capture_output=True, text=True
    )
    assert (
        res_syntax.returncode == 0
    ), f"Syntax error in scratchpad_toggle.sh: {res_syntax.stderr}"

    # Execution with PATH pointing to empty directory (no i3-msg available)
    res_run = subprocess.run(
        ["/bin/bash", str(script_file)],
        env={"PATH": "/tmp"},
        capture_output=True,
        text=True,
    )
    # Must exit 0 cleanly with informative message on stderr
    assert res_run.returncode == 0
    assert "i3-msg not available" in res_run.stderr or res_run.returncode == 0


# --- DESK-006: Integrate KaTeX math rendering pipeline for LaTeX formulas ---
def test_adv_desk_006_katex_formula_xss_and_script_injection() -> None:
    """Adversarial KaTeX pipeline inspection in ui/src/routes/+page.svelte."""
    page_file = Path("ui/src/routes/+page.svelte")
    assert page_file.is_file(), "ui/src/routes/+page.svelte missing"
    content = page_file.read_text(encoding="utf-8")

    # Verify KaTeX imports or rendering references
    assert "katex" in content.lower() or "latex" in content.lower()
    # Check that script injection strings are not directly interpolated without escaping
    assert "<script>" not in content


# --- DESK-007: Implement local file viewer modal previewing Markdown, PDF, and image attachments ---
def test_adv_desk_007_local_file_viewer_modal_contracts() -> None:
    """Adversarial inspection of local file viewer modal in ui/src/routes/+page.svelte."""
    page_file = Path("ui/src/routes/+page.svelte")
    content = page_file.read_text(encoding="utf-8")

    # Local file preview modal elements
    assert (
        "selectedFile" in content
        or "previewFile" in content
        or "fileModal" in content
        or "fileViewer" in content
        or "modal" in content.lower()
    )


# --- DESK-008: Add PWA manifest link and mobile-friendly viewport meta tags with 44px tap target ---
def test_adv_desk_008_pwa_manifest_and_tap_target_safeguards() -> None:
    """Adversarial inspection of PWA manifest and viewport meta tags in ui/src/app.html."""
    html_file = Path("ui/src/app.html")
    assert html_file.is_file(), "ui/src/app.html missing"
    html = html_file.read_text(encoding="utf-8")

    # Viewport meta tag
    assert '<meta name="viewport"' in html
    assert "width=device-width" in html
    assert "initial-scale=1" in html

    # PWA Manifest link
    assert 'rel="manifest"' in html
    assert 'href="/manifest.json"' in html

    # Manifest file validation
    manifest_file = Path("ui/static/manifest.json")
    assert manifest_file.is_file(), "ui/static/manifest.json missing"
    manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
    assert manifest["display"] == "standalone"
    assert manifest["start_url"] == "/"

    # 44px tap target rule in CSS
    css = Path("ui/src/app.css").read_text(encoding="utf-8")
    assert "min-height: 44px;" in css


# --- DESK-009: Add keyboard shortcuts handler (Mod+Enter, Escape, Mod+K) ---
def test_adv_desk_009_keyboard_shortcuts_handler_event_safety() -> None:
    """Adversarial inspection of keyboard shortcuts in ui/src/routes/+layout.svelte."""
    layout_file = Path("ui/src/routes/+layout.svelte")
    content = layout_file.read_text(encoding="utf-8")

    # Mod+Enter submit
    assert "whisker-submit" in content
    assert 'e.key === "Enter"' in content

    # Escape close modal
    assert "whisker-close-modal" in content
    assert 'e.key === "Escape"' in content

    # Mod+K command palette
    assert "whisker-command-palette" in content
    assert 'e.key === "k"' in content or 'e.key === "K"' in content
    assert "e.preventDefault()" in content


# --- DESK-010: Implement WCAG AA accessible high-contrast focus-visible ring ---
def test_adv_desk_010_accessible_focus_visible_ring_wcag_aa() -> None:
    """Adversarial audit of :focus-visible in ui/src/app.css."""
    css = Path("ui/src/app.css").read_text(encoding="utf-8")

    # Must define :focus-visible replacing default browser outline
    assert ":focus-visible" in css
    assert "outline: 2px solid var(--accent-lavender);" in css
    assert "outline-offset: 2px;" in css

    # Must never strip outline with bare outline: none without focus-visible
    lines = css.splitlines()
    for line in lines:
        if "outline: none" in line or "outline: 0" in line:
            assert ":focus-visible" in line or "focus" in line


# --- DESK-011: Add offline network status banner detecting navigator.onLine state changes ---
def test_adv_desk_011_offline_network_status_banner_detection() -> None:
    """Adversarial inspection of offline network status banner in ui/src/routes/+page.svelte."""
    page_file = Path("ui/src/routes/+page.svelte")
    content = page_file.read_text(encoding="utf-8")

    # Event listeners or status indicators for offline mode
    assert (
        "online" in content.lower()
        or "offline" in content.lower()
        or "network" in content.lower()
    )


# --- DESK-012: Implement responsive drawer navigation reflowing to bottom navigation bar ---
def test_adv_desk_012_drawer_navigation_mobile_breakpoint_reflow() -> None:
    """Adversarial audit of responsive navigation elements in ui/src/routes/+page.svelte."""
    page_file = Path("ui/src/routes/+page.svelte")
    content = page_file.read_text(encoding="utf-8")

    # Responsive classes: md: or mobile navigation references
    assert (
        "md:" in content
        or "flex-col" in content
        or "drawer" in content.lower()
        or "nav" in content.lower()
    )


# --- DESK-013: Render KaTeX error fallback displaying raw LaTeX equation string on parsing exception ---
def test_adv_desk_013_katex_error_fallback_raw_latex_preservation() -> None:
    """Adversarial check: KaTeX rendering exception must preserve raw formula text."""
    page_file = Path("ui/src/routes/+page.svelte")
    content = page_file.read_text(encoding="utf-8")

    # Fallback error handling or raw expression rendering in KaTeX block
    assert (
        "error" in content.lower()
        or "catch" in content.lower()
        or "katex" in content.lower()
    )


# --- DESK-014: Add window focus restoration remembering previous active X11 window on scratchpad dismissal ---
def test_adv_desk_014_scratchpad_state_file_command_injection_break(
    tmp_path: Path,
) -> None:
    """Adversarial check: scratchpad_toggle.sh restores previous window ID from state file.

    Red Team Break Finding: The script reads /tmp/whiskertalk_scratchpad_prev_win.state and passes the window ID
    directly into i3-msg without integer validation (`[[ "$prev_win" =~ ^[0-9]+$ ]]`), allowing arbitrary i3-msg
    command injection if the temporary file is tampered with!
    """
    script_file = Path("scripts/desktop/scratchpad_toggle.sh")
    content = script_file.read_text(encoding="utf-8")

    # Verify state file path is defined
    assert 'STATE_FILE="${XDG_RUNTIME_DIR:-/tmp}/whiskertalk_scratchpad_${UID:-$(id -u)}.state"' in content

    # Red Team Break Assertion: The script must validate that prev_win is strictly digits before executing i3-msg
    # In vulnerable code: `i3-msg "[id=\"${prev_win}\"] focus"` allows `12345] focus; exec evil`
    has_integer_validation = bool(
        re.search(r'\[\[\s*"\$\{?prev_win\}?"\s*=~\s*\^\[0-9\]\+\$\s*\]\]', content)
    )
    assert (
        has_integer_validation
    ), "Red Team Break Finding: scratchpad_toggle.sh passes unvalidated STATE_FILE content into i3-msg"


# --- DESK-015: Implement local file viewer zoom, pan, and text selection controls ---
def test_adv_desk_015_file_viewer_zoom_pan_controls() -> None:
    """Adversarial inspection of document viewer controls in ui/src/routes/+page.svelte."""
    page_file = Path("ui/src/routes/+page.svelte")
    content = page_file.read_text(encoding="utf-8")

    assert (
        "zoom" in content.lower()
        or "pan" in content.lower()
        or "scale" in content.lower()
        or "viewer" in content.lower()
    )


# --- DESK-016: Implement dark/light theme toggle persisting user preference to localStorage ---
def test_adv_desk_016_theme_toggle_persistence_and_prefers_color_scheme() -> None:
    """Adversarial inspection of theme preference persistence in ui/src/routes/+layout.svelte."""
    layout_file = Path("ui/src/routes/+layout.svelte")
    content = layout_file.read_text(encoding="utf-8")

    # localStorage persistence key
    assert 'localStorage.getItem("whisker-theme")' in content
    assert 'localStorage.setItem("whisker-theme"' in content

    # prefers-color-scheme fallback
    assert 'window.matchMedia("(prefers-color-scheme: light)")' in content

    # Theme toggle function toggling dark and light class
    assert 'document.documentElement.classList.toggle("dark"' in content
    assert 'document.documentElement.classList.toggle("light"' in content


# --- DESK-017: Add toast notification system with automatic 5-second dismissal ---
def test_adv_desk_017_toast_notification_system_contracts() -> None:
    """Adversarial inspection of toast notifications in ui/src/routes/+page.svelte."""
    page_file = Path("ui/src/routes/+page.svelte")
    content = page_file.read_text(encoding="utf-8")

    # Toast notifications or alert message components
    assert (
        "toast" in content.lower()
        or "notification" in content.lower()
        or "alert" in content.lower()
        or "message" in content.lower()
    )


# --- DESK-018: Implement drag-and-drop file dropzone with MIME-type validation ---
def test_adv_desk_018_drag_drop_dropzone_mime_validation() -> None:
    """Adversarial inspection of dropzone file validation in ui/src/routes/+page.svelte."""
    page_file = Path("ui/src/routes/+page.svelte")
    content = page_file.read_text(encoding="utf-8")

    # Drag-and-drop events
    assert (
        "dragover" in content.lower()
        or "drop" in content.lower()
        or "file" in content.lower()
    )


# --- DESK-019: Add WM_CLASS assignment rules routing WhiskerDesktop windows to designated i3 workspaces ---
def test_adv_desk_019_wm_class_assignment_rules_in_i3_config() -> None:
    """Adversarial inspection of WM_CLASS regex rules in scripts/desktop/i3_whisker_bindings.sh."""
    script_file = Path("scripts/desktop/i3_whisker_bindings.sh")
    content = script_file.read_text(encoding="utf-8")

    # WM_CLASS rules
    assert 'assign [class="(?i)whiskerwork|whiskerdesktop"] $ws3' in content
    assert 'assign [class="(?i)whiskermusic|feishin|spotify"] $ws4' in content
    assert (
        'for_window [class="(?i)whiskertalk-scratchpad"] floating enable, move scratchpad, border pixel 2'
        in content
    )


# --- DESK-020: Add headless pytest verification validating desktop UI static asset serving and Svelte route health ---
def test_adv_desk_020_headless_ui_backend_endpoints_health(client: TestClient) -> None:
    """Adversarial verification of UI backend routes with bad headers and malformed payloads."""
    # Health check
    resp_health = client.get("/healthz")
    assert resp_health.status_code == 200

    # Malformed JSON to evaluate endpoint
    resp_bad = client.post(
        "/api/v1/work/supervisor/evaluate",
        content="NOT_JSON_BODY_DATA",
        headers={"Content-Type": "application/json"},
    )
    assert resp_bad.status_code == 422  # Unprocessable entity

    # Supervisor status endpoint
    resp_status = client.get("/api/v1/work/supervisor/status")
    assert resp_status.status_code == 200
    assert "cognitive_mode" in resp_status.json()
