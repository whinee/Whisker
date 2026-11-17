"""Whisker CLI command router and dispatch interface."""

from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

from whisker.ide.sideloader import install_vsix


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
    desktop_parser.add_argument("--window-type", choices=["WhiskerWork", "WhiskerChat", "WhiskerCode"], help="Directly spawn native window with designated WM_CLASS for i3wm")

    return parser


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


def run_desktop(args: argparse.Namespace) -> int:
    """Launch WhiskerDesktop Electron process."""
    repo_root = Path(__file__).resolve().parent.parent
    desktop_dir = repo_root / "desktop"

    electron_bin = os.environ.get("ELECTRON_BIN", "electron")
    cmd = [electron_bin, str(desktop_dir), f"--mode={args.mode}"]
    if args.window_type:
        cmd.append(f"--window-type={args.window_type}")

    try:
        subprocess.run(cmd, cwd=str(desktop_dir), check=False)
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
    else:
        parser.print_help()
        return 0


if __name__ == "__main__":
    sys.exit(main())
