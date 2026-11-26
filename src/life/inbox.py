"""P01.01 Inbox & Unclassified File Triage Monitor: JD routing, screenshot categorization, and sensitive Downloads warning."""

from __future__ import annotations

import os
import re
import shutil
from pathlib import Path
from typing import Any

JOHNNY_DECIMAL_PATTERN = re.compile(
    r"(?:[A-Z]\d{2}\.\d{2}|(?!\b00[.-]00\b)\b\d{2}[.-]\d{2}\b)"
)
SCREENSHOT_NAME_PATTERN = re.compile(
    r"(?i)(screenshot|screen_shot|flameshot|grim|prtscr|screencap|capture|\bscrn\b)"
)
IMAGE_EXTENSIONS: frozenset[str] = frozenset(
    {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp"}
)

DOWNLOADS_SENSITIVITY_BANNER: str = (
    "====================================================================\n"
    "⚠️ [WARNING] SENSITIVE / ADULT CONTENT PRIVACY NOTICE ⚠️\n"
    "The Downloads directory may contain adult content, sensitive media, or\n"
    "unclassified personal files. Acknowledge warning before viewing preview.\n"
    "===================================================================="
)


class SensitiveDownloadsPreviewError(PermissionError):
    """Raised when previewing downloads directory without explicit privacy acknowledgment."""


def has_johnny_decimal_id(path_or_name: str | Path) -> bool:
    """Check if filename or path contains a valid Johnny.Decimal identifier."""
    name = Path(path_or_name).name
    return bool(JOHNNY_DECIMAL_PATTERN.search(name))


def is_screenshot(path_or_name: str | Path) -> bool:
    """Identify if file is a screenshot image based on extension and naming conventions."""
    p = Path(path_or_name)
    if p.suffix.lower() not in IMAGE_EXTENSIONS:
        return False
    return bool(SCREENSHOT_NAME_PATTERN.search(p.name))


def get_sensitivity_warning_banner() -> str:
    """Return mandatory adult-content and sensitivity warning banner."""
    return DOWNLOADS_SENSITIVITY_BANNER


def _get_unique_dest(dest: Path) -> Path:
    """Return collision-free destination path to prevent silent evidence overwrites."""
    if not dest.exists() and not dest.is_symlink():
        return dest
    stem = dest.stem
    suffix = dest.suffix
    counter = 1
    while True:
        candidate = dest.parent / f"{stem}_{counter}{suffix}"
        if not candidate.exists() and not candidate.is_symlink():
            return candidate
        counter += 1


def _move_file_or_symlink(src: Path, dest: Path) -> Path:
    """Move a file or symlink without dereferencing or deleting external targets."""
    safe_dest = _get_unique_dest(dest)
    if src.is_symlink():
        target = os.readlink(src)
        safe_dest.symlink_to(target)
        src.unlink()
        return safe_dest
    shutil.move(str(src), str(safe_dest))
    return safe_dest


def triage_file(
    file_path: Path | str,
    p01_inbox_dir: Path | str | None = None,
    system_dir: Path | str | None = None,
    inbox_dir: Path | str | None = None,
    **kwargs: Any,
) -> tuple[Path, str]:
    """
    Automated triage rules:
    - Categorize screenshot images into 00-09 System/ (LIFE-015).
    - Route unclassified files missing Johnny.Decimal IDs to P01.01 Inbox (LIFE-008).
    - Leave classified Johnny.Decimal files in place or categorized.
    """
    src = Path(file_path)
    if not src.exists() and not src.is_symlink():
        raise FileNotFoundError(f"Source file not found: {src}")

    target_inbox = inbox_dir or p01_inbox_dir or "P01.01 Inbox"
    inbox = Path(target_inbox).resolve()
    inbox.mkdir(parents=True, exist_ok=True)

    # Rule 1: Screenshot images -> 00-09 System/ (LIFE-015)
    if is_screenshot(src):
        target_system_dir = (
            Path(system_dir).resolve()
            if system_dir
            else (inbox.parent / "00-09 System")
        )
        target_system_dir.mkdir(parents=True, exist_ok=True)
        dest = target_system_dir / src.name
        final_dest = _move_file_or_symlink(src, dest)
        return final_dest, "system_screenshots"

    # Rule 2: Unclassified missing-ID files -> P01.01 Inbox (LIFE-008)
    if not has_johnny_decimal_id(src):
        dest = inbox / src.name
        final_dest = _move_file_or_symlink(src, dest)
        return final_dest, "unclassified_inbox"

    # Rule 3: Already has Johnny.Decimal identifier
    return src, "johnny_decimal_classified"


class UnclassifiedFileMonitor:
    """
    Monitors unclassified files and routes missing-ID files to P01.01 Inbox,
    categorizes screenshots to 00-09 System, and displays sensitivity warnings before Downloads previews.
    """

    def __init__(
        self,
        p01_inbox_dir: Path | str = "P01.01 Inbox",
        system_dir: Path | str = "00-09 System",
    ) -> None:
        self.p01_inbox_dir = Path(p01_inbox_dir)
        self.system_dir = Path(system_dir)

    def triage(self, file_path: Path | str) -> tuple[Path, str]:
        """Triage single file according to Johnny.Decimal, screenshot, and inbox quarantine rules."""
        return triage_file(file_path, self.p01_inbox_dir, self.system_dir)

    def scan_and_triage(
        self,
        watch_dir: Path | str,
    ) -> list[dict[str, Any]]:
        """Scan directory and triage all files according to automated rules."""
        watch_path = Path(watch_dir).resolve()
        if not watch_path.exists():
            return []

        results: list[dict[str, Any]] = []
        for item in sorted(watch_path.iterdir()):
            if item.is_file():
                dest, category = self.triage(item)
                results.append(
                    {
                        "source": item.name,
                        "destination": str(dest),
                        "category": category,
                    }
                )
        return results

    def preview_downloads(
        self,
        downloads_dir: Path | str,
        acknowledged: bool = False,
        must_acknowledge: bool = False,
    ) -> tuple[str, list[dict[str, Any]] | None]:
        """
        Renders mandatory adult-content & sensitivity warning banner before Downloads preview (LIFE-009).
        If acknowledged is False, hides file listings and displays only the sensitivity warning banner.
        """
        banner = DOWNLOADS_SENSITIVITY_BANNER
        if not acknowledged:
            if must_acknowledge:
                raise SensitiveDownloadsPreviewError(
                    "Adult-content & sensitivity warning banner must be acknowledged before viewing Downloads preview."
                )
            return banner, None

        dl_path = Path(downloads_dir).resolve()
        if not dl_path.exists():
            return banner, []

        entries: list[dict[str, Any]] = []
        for file in sorted(dl_path.iterdir()):
            if file.is_file():
                entries.append(
                    {
                        "name": file.name,
                        "size": file.stat().st_size,
                        "has_jd_id": has_johnny_decimal_id(file),
                        "is_screenshot": is_screenshot(file),
                    }
                )
        return banner, entries
