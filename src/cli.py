"""Whisker CLI command router and dispatch interface."""

from __future__ import annotations

import argparse
import os
import stat
import subprocess
import sys
from pathlib import Path

from whisker.backup import throttle
from whisker.ide.sideloader import install_vsix

API_KEY_PATH = Path.home() / ".config" / "whisker" / "api-key"
API_HOST = "127.0.0.1"
API_PORT = 8000


class ApiKeyError(RuntimeError):
    """The API key file is missing, not a regular file, not mode 600, or empty."""


def load_api_key(path: Path | None = None) -> str:
    """Return the API key stored in ``path`` (default ``API_KEY_PATH``).

    Refuses symlinks, non-regular files, any mode other than 0600, and empty keys.
    The key value never appears in error messages.
    """
    key_path = path or API_KEY_PATH
    try:
        st = key_path.lstat()
    except FileNotFoundError as err:
        raise ApiKeyError(f"API key file not found: {key_path}") from err
    if not stat.S_ISREG(st.st_mode):
        raise ApiKeyError(f"API key path is not a regular file: {key_path}")
    mode = stat.S_IMODE(st.st_mode)
    if mode != 0o600:
        raise ApiKeyError(f"API key file must be mode 600 (found {mode:o}): {key_path}")
    key = key_path.read_text(encoding="utf-8").strip()
    if not key:
        raise ApiKeyError(f"API key file is empty: {key_path}")
    return key


def build_parser() -> argparse.ArgumentParser:
    """Construct command-line argument parser."""
    parser = argparse.ArgumentParser(
        prog="whisker",
        description="Whisker cyberdeck and operational supervision command-line interface.",
    )
    subparsers = parser.add_subparsers(dest="command", help="Available subcommands")

    # --- IDE Subcommand Group ---
    ide_parser = subparsers.add_parser("ide", help="Embedded IDE and workbench administration")
    ide_sub = ide_parser.add_subparsers(dest="ide_action", help="IDE actions")

    install_ext_parser = ide_sub.add_parser("install-ext", help="Download and sideload a .vsix extension")
    install_ext_parser.add_argument("extension_id", help="Marketplace extension ID (e.g. 'ms-python.python')")
    install_ext_parser.add_argument("--extensions-dir", default=None, help="Custom target extensions directory")
    install_ext_parser.add_argument("--version", default="latest", help="Target extension version (default: 'latest')")
    install_ext_parser.add_argument("--dry-run", action="store_true", help="Simulate installation without writing files")

    # --- Desktop Subcommand Group ---
    desktop_parser = subparsers.add_parser("desktop", help="Launch WhiskerDesktop Castlabs shell")
    desktop_parser.add_argument("--mode", default="split-horizontal", choices=["split-horizontal", "split-vertical", "single-work", "single-code", "single-chat"], help="Initial pane layout mode")
    desktop_parser.add_argument("--window-type", choices=["WhiskerWork", "WhiskerChat", "WhiskerCode", "WhiskerMusic"], help="Directly spawn native window with designated WM_CLASS for i3wm")

    # --- Backup Subcommand Group ---
    backup_parser = subparsers.add_parser("backup", help="Backup governor administration")
    backup_sub = backup_parser.add_subparsers(dest="backup_action", help="Backup actions")
    throttle_parser = backup_sub.add_parser("throttle", help="Set backup throttle mode")
    throttle_parser.add_argument("mode", choices=sorted(throttle.VALID_MODES))
    backup_sub.add_parser("governor", help="Run the governor loop (systemd service)")
    scan_parser = backup_sub.add_parser(
        "review-scan",
        aliases=["client-review-scan"],
        help="Scan client repos for 6-month review mark",
    )
    scan_parser.add_argument("repos", nargs="*", help="Client repo slugs to scan")

    # --- Core API Server ---
    subparsers.add_parser(
        "serve",
        help=f"Run the core API on {API_HOST}:{API_PORT} with the key from {API_KEY_PATH}",
    )

    top_scan = subparsers.add_parser(
        "client-review-scan",
        help="Scan client repos for 6-month review mark",
    )
    top_scan.add_argument("repos", nargs="*", help="Client repo slugs to scan")

    return parser


def run_backup_throttle(args: argparse.Namespace) -> int:
    """Store the backup throttle mode read by whisker-backup-governor."""
    try:
        path = throttle.write_mode(args.mode)
    except (OSError, ValueError) as err:
        print(f"[whisker-backup] Error setting mode {args.mode}: {err}", file=sys.stderr)
        return 1
    print(f"[whisker-backup] mode={args.mode} state={path}")
    return 0


def run_ide_install_ext(args: argparse.Namespace) -> int:
    """Execute vsix extension sideloading command."""
    try:
        dest = install_vsix(
            extension_id=args.extension_id,
            extensions_dir=args.extensions_dir,
            version=args.version,
            dry_run=args.dry_run,
        )
        action_verb = "Simulated install of" if args.dry_run else "Successfully sideloaded"
        print(f"[WhiskerIDE] {action_verb} {args.extension_id} -> {dest}")
        return 0
    except (RuntimeError, OSError, ValueError, KeyError) as err:
        print(f"[WhiskerIDE] Error installing {args.extension_id}: {err}", file=sys.stderr)
        return 1


def run_serve(args: argparse.Namespace) -> int:
    """Start uvicorn on loopback with WHISKER_API_KEY read from the key file."""
    try:
        key = load_api_key()
    except (ApiKeyError, OSError) as err:
        print(f"[whisker-serve] Refusing to start: {err}", file=sys.stderr)
        return 1

    # The app reads WHISKER_API_KEY at import time, so set it before uvicorn imports the app.
    os.environ["WHISKER_API_KEY"] = key
    import uvicorn

    uvicorn.run("whisker.core.app:app", host=API_HOST, port=API_PORT)
    return 0


def run_desktop(args: argparse.Namespace) -> int:
    """Launch WhiskerDesktop Electron process."""
    repo_root = Path(__file__).resolve().parent.parent
    desktop_dir = repo_root / "desktop"

    electron_bin = os.environ.get("ELECTRON_BIN", "electron")
    cmd = [electron_bin, str(desktop_dir), f"--mode={args.mode}"]
    if args.window_type:
        cmd.append(f"--window-type={args.window_type}")

    # The api-bridge reads WHISKER_API_KEY from its environment. Desktop still starts
    # without a key; API calls are then unauthenticated and the core answers 503 or 401.
    env = os.environ.copy()
    try:
        env["WHISKER_API_KEY"] = load_api_key()
    except (ApiKeyError, OSError) as err:
        print(f"[WhiskerDesktop] API key not loaded: {err}", file=sys.stderr)

    try:
        subprocess.run(cmd, cwd=str(desktop_dir), env=env, check=False)
        return 0
    except FileNotFoundError:
        print(f"[WhiskerDesktop] Error: '{electron_bin}' not found on PATH. Install electron or set ELECTRON_BIN.", file=sys.stderr)
        return 1


def main(argv: list[str] | None = None) -> int:
    """Main CLI entrypoint."""
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "ide":
        if args.ide_action == "install-ext":
            return run_ide_install_ext(args)
        parser.parse_args(["ide", "--help"])
        return 0
    elif args.command == "desktop":
        return run_desktop(args)
    elif args.command == "serve":
        return run_serve(args)
    elif args.command == "backup":
        if args.backup_action == "throttle":
            return run_backup_throttle(args)
        if args.backup_action == "governor":
            from whisker.backup.governor import run_governor
            run_governor()
            return 0
        if args.backup_action in {"review-scan", "client-review-scan"}:
            from whisker.core.client_review_scan import main as run_scan_main
            return run_scan_main(args.repos)
        parser.parse_args(["backup", "--help"])
        return 0
    elif args.command == "client-review-scan":
        from whisker.core.client_review_scan import main as run_scan_main
        return run_scan_main(args.repos)
    else:
        parser.print_help()
        return 0


if __name__ == "__main__":
    sys.exit(main())
