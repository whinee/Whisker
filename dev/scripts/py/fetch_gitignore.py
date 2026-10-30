#!/usr/bin/env python3
"""gitignore.io template fetcher, cache manager, and combiner.

Queries https://www.toptal.com/developers/gitignore/api/, caches templates
locally with TTL (default 7 days), and outputs clean section headers.
Enforces gitignore rules (e.g. replacing any **/t* with **/t and **/t.*).
"""

from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Dict, List, Optional, Tuple

API_BASE = "https://www.toptal.com/developers/gitignore/api"
DEFAULT_TTL_SECONDS = 7 * 86400  # 7 days
DEFAULT_CACHE_DIR = Path.home() / ".config" / "gitignore_cache"
USER_AGENT = "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"

GITIGNORE_SECTION_HEADER = """################################################################################
#                                 GITIGNORE.IO                                 #
################################################################################"""


def get_cache_dir(override: Optional[str] = None) -> Path:
    if override:
        path = Path(override).expanduser().resolve()
    elif "GITIGNORE_CACHE_DIR" in os.environ:
        path = Path(os.environ["GITIGNORE_CACHE_DIR"]).expanduser().resolve()
    else:
        path = DEFAULT_CACHE_DIR
    path.mkdir(parents=True, exist_ok=True)
    (path / "templates").mkdir(parents=True, exist_ok=True)
    return path


def load_metadata(cache_dir: Path) -> dict:
    meta_file = cache_dir / "metadata.json"
    if meta_file.exists():
        try:
            with open(meta_file, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}
    return {}


def save_metadata(cache_dir: Path, data: dict) -> None:
    meta_file = cache_dir / "metadata.json"
    with open(meta_file, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, sort_keys=True)


def fetch_from_network(endpoint: str) -> str:
    url = f"{API_BASE}/{endpoint}"
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            return resp.read().decode("utf-8")
    except urllib.error.HTTPError as e:
        if e.code == 404:
            raise ValueError(f"Template '{endpoint}' not found on gitignore.io (HTTP 404)")
        raise RuntimeError(f"HTTP error {e.code} fetching {url}: {e.reason}")
    except Exception as e:
        raise RuntimeError(f"Network error fetching {url}: {e}")


def sanitize_rules(content: str) -> str:
    """Sanitize gitignore rules.

    Replaces **/t* with **/t and **/t.* (NEVER **/t*).
    """
    lines = content.splitlines()
    sanitized_lines = []
    for line in lines:
        stripped = line.strip()
        if stripped == "**/t*":
            sanitized_lines.append("**/t")
            sanitized_lines.append("**/t.*")
        elif stripped.startswith("**/t*"):
            # If followed by comment or inline
            sanitized_lines.append(line.replace("**/t*", "**/t\n**/t.*"))
        else:
            sanitized_lines.append(line)
    return "\n".join(sanitized_lines)


def clean_section(name: str, raw_content: str) -> str:
    """Strip website wrapper comments, leaving clean section headers."""
    lines = raw_content.splitlines()
    body_lines: List[str] = []
    has_header = False

    for line in lines:
        # Skip web banner lines
        if line.startswith("# Created by https://www.toptal.com/developers/gitignore/api"):
            continue
        if line.startswith("# Edit at https://www.toptal.com/developers/gitignore"):
            continue
        if line.startswith("# End of https://www.toptal.com/developers/gitignore"):
            continue
        if line.strip().startswith(f"### {name} ###") or line.strip().startswith("###"):
            has_header = True
        body_lines.append(line)

    text = "\n".join(body_lines).strip()
    if not has_header:
        text = f"### {name} ###\n{text}"

    return sanitize_rules(text)


def get_template(
    target: str,
    cache_dir: Path,
    ttl_seconds: int = DEFAULT_TTL_SECONDS,
    force_refresh: bool = False,
    offline_only: bool = False,
) -> Tuple[str, datetime.datetime]:
    target_clean = target.strip().lower()
    meta = load_metadata(cache_dir)
    template_file = cache_dir / "templates" / f"{target_clean}.txt"

    target_meta = meta.get(target_clean, {})
    cached_timestamp = target_meta.get("timestamp", 0)
    now = datetime.datetime.now(datetime.timezone.utc).timestamp()
    is_fresh = (now - cached_timestamp) < ttl_seconds

    if template_file.exists() and not force_refresh:
        if is_fresh or offline_only:
            with open(template_file, "r", encoding="utf-8") as f:
                content = f.read()
            dt = datetime.datetime.fromtimestamp(
                cached_timestamp or template_file.stat().st_mtime,
                tz=datetime.timezone.utc,
            )
            return content, dt

    if offline_only:
        raise RuntimeError(f"Template '{target_clean}' not in local cache and offline mode enabled.")

    # Fetch from network
    try:
        content = fetch_from_network(target_clean)
        dt = datetime.datetime.now(datetime.timezone.utc)
        with open(template_file, "w", encoding="utf-8") as f:
            f.write(content)
        meta[target_clean] = {
            "name": target_clean,
            "timestamp": dt.timestamp(),
            "fetched_at": dt.isoformat(),
            "url": f"{API_BASE}/{target_clean}",
        }
        save_metadata(cache_dir, meta)
        return content, dt
    except Exception as e:
        if template_file.exists():
            sys.stderr.write(f"Warning: network fetch failed ({e}); using stale cached template for '{target_clean}'\n")
            with open(template_file, "r", encoding="utf-8") as f:
                content = f.read()
            dt = datetime.datetime.fromtimestamp(
                cached_timestamp or template_file.stat().st_mtime,
                tz=datetime.timezone.utc,
            )
            return content, dt
        raise


def combine_templates(
    targets: List[str],
    cache_dir: Path,
    ttl_seconds: int = DEFAULT_TTL_SECONDS,
    force_refresh: bool = False,
    offline_only: bool = False,
) -> str:
    cleaned_targets = [t.strip().lower() for t in targets if t.strip()]
    if not cleaned_targets:
        return ""

    sections = []
    latest_dt = datetime.datetime.min.replace(tzinfo=datetime.timezone.utc)

    for target in cleaned_targets:
        raw_content, dt = get_template(
            target,
            cache_dir=cache_dir,
            ttl_seconds=ttl_seconds,
            force_refresh=force_refresh,
            offline_only=offline_only,
        )
        if dt > latest_dt:
            latest_dt = dt
        section = clean_section(target.capitalize(), raw_content)
        sections.append(section)

    targets_str = ",".join(cleaned_targets)
    date_str = latest_dt.strftime("%Y-%m-%d %H:%M:%S UTC")

    header_block = f"""{GITIGNORE_SECTION_HEADER}

# Generated from gitignore.io-fetched templates
# Targets: {targets_str}
# Last updated: {date_str}"""

    body = "\n\n".join(sections)
    footer = f"# End of {API_BASE}/{targets_str}"

    return f"{header_block}\n\n{body}\n\n{footer}\n"


def parse_targets(args_targets: List[str]) -> List[str]:
    targets = []
    for item in args_targets:
        parts = re.split(r"[,\s]+", item)
        for part in parts:
            if part.strip():
                targets.append(part.strip().lower())
    return targets


def cmd_fetch(args: argparse.Namespace) -> int:
    cache_dir = get_cache_dir(args.cache_dir)
    targets = parse_targets(args.targets)
    if not targets:
        sys.stderr.write("Error: no targets specified.\n")
        return 1

    ttl = args.ttl_days * 86400
    try:
        output = combine_templates(
            targets,
            cache_dir=cache_dir,
            ttl_seconds=ttl,
            force_refresh=args.refresh,
            offline_only=args.offline,
        )
    except Exception as e:
        sys.stderr.write(f"Error: {e}\n")
        return 2

    if args.update_file:
        update_gitignore_file(Path(args.update_file), output)
        print(f"Updated {args.update_file} with gitignore.io section.")
    else:
        sys.stdout.write(output)
    return 0


def cmd_combine(args: argparse.Namespace) -> int:
    args.offline = True
    args.refresh = False
    return cmd_fetch(args)


def cmd_refresh(args: argparse.Namespace) -> int:
    args.refresh = True
    args.offline = False
    cache_dir = get_cache_dir(args.cache_dir)
    targets = parse_targets(args.targets)
    if not targets:
        meta = load_metadata(cache_dir)
        targets = list(meta.keys())
        if not targets:
            sys.stderr.write("No targets specified and no cached templates found to refresh.\n")
            return 1
    args.targets = targets
    return cmd_fetch(args)


def cmd_check(args: argparse.Namespace) -> int:
    cache_dir = get_cache_dir(args.cache_dir)
    meta = load_metadata(cache_dir)
    targets = parse_targets(args.targets) if args.targets else list(meta.keys())

    if not targets:
        print("No cached templates found.")
        return 0

    now = datetime.datetime.now(datetime.timezone.utc).timestamp()
    ttl = args.ttl_days * 86400

    print(f"{'Target':<20} {'Status':<10} {'Age (days)':<12} {'Last Updated'}")
    print("-" * 65)

    any_stale = False
    for target in sorted(targets):
        target_clean = target.lower()
        t_meta = meta.get(target_clean)
        tpl_path = cache_dir / "templates" / f"{target_clean}.txt"

        if not tpl_path.exists() or not t_meta:
            print(f"{target_clean:<20} {'MISSING':<10} {'-':<12} Never")
            any_stale = True
            continue

        ts = t_meta.get("timestamp", 0)
        age_days = (now - ts) / 86400.0
        fetched_at = t_meta.get("fetched_at", "Unknown")
        if age_days > args.ttl_days:
            status = "STALE"
            any_stale = True
        else:
            status = "OK"

        print(f"{target_clean:<20} {status:<10} {age_days:<12.1f} {fetched_at}")

    return 1 if any_stale else 0


def cmd_list(args: argparse.Namespace) -> int:
    cache_dir = get_cache_dir(args.cache_dir)
    list_cache_file = cache_dir / "list.txt"

    raw = ""
    if list_cache_file.exists() and not args.refresh:
        with open(list_cache_file, "r", encoding="utf-8") as f:
            raw = f.read()
    else:
        try:
            raw = fetch_from_network("list")
            with open(list_cache_file, "w", encoding="utf-8") as f:
                f.write(raw)
        except Exception as e:
            if list_cache_file.exists():
                sys.stderr.write(f"Warning: network list fetch failed ({e}); using cached list\n")
                with open(list_cache_file, "r", encoding="utf-8") as f:
                    raw = f.read()
            else:
                sys.stderr.write(f"Error fetching list: {e}\n")
                return 2

    items = sorted([item.strip() for item in raw.replace("\n", ",").split(",") if item.strip()])
    if args.filter:
        pattern = re.compile(args.filter, re.IGNORECASE)
        items = [i for i in items if pattern.search(i)]

    print(f"Total templates ({len(items)}):")
    for i in items:
        print(i)
    return 0


def update_gitignore_file(filepath: Path, gitignore_io_block: str) -> None:
    """Updates only the GITIGNORE.IO section in the file, keeping others intact."""
    if not filepath.exists():
        with open(filepath, "w", encoding="utf-8") as f:
            f.write(gitignore_io_block)
        return

    with open(filepath, "r", encoding="utf-8") as f:
        content = f.read()

    # Search for GITIGNORE.IO section
    marker = "################################################################################\n#                                 GITIGNORE.IO                                 #"
    idx = content.find(marker)
    if idx != -1:
        # Keep everything before marker
        prefix = content[:idx].rstrip()
        # Find where the section ends: check for following section or EOF
        # If any user unignored rules were appended after gitignore.io section
        rest = content[idx:]
        end_marker = re.search(r"\n# End of https://www\.toptal\.com/developers/gitignore/api/[^\n]*\n", rest)
        if end_marker:
            suffix = rest[end_marker.end():].lstrip()
        else:
            suffix = ""
        new_content = f"{prefix}\n\n{gitignore_io_block.strip()}"
        if suffix:
            new_content = f"{new_content}\n\n{suffix}"
        else:
            new_content = f"{new_content}\n"
    else:
        new_content = f"{content.rstrip()}\n\n{gitignore_io_block}"

    # Verify no **/t* exists anywhere
    new_content = sanitize_rules(new_content)

    with open(filepath, "w", encoding="utf-8") as f:
        f.write(new_content)


def main() -> int:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument(
        "--cache-dir",
        default=None,
        help=f"Directory to store cached templates (default: {DEFAULT_CACHE_DIR})",
    )
    common.add_argument(
        "--ttl-days",
        type=float,
        default=7.0,
        help="Cache TTL in days (default: 7.0)",
    )

    parser = argparse.ArgumentParser(
        description="gitignore.io fetcher, local cache manager, and combiner.",
        parents=[common],
    )

    subparsers = parser.add_subparsers(dest="command")

    # fetch command
    p_fetch = subparsers.add_parser("fetch", help="Fetch (or use cached) and combine templates", parents=[common])
    p_fetch.add_argument("targets", nargs="+", help="Target templates (e.g. linux macos python)")
    p_fetch.add_argument("--refresh", action="store_true", help="Force refresh from network")
    p_fetch.add_argument("--offline", action="store_true", help="Offline only (error if not in cache)")
    p_fetch.add_argument("--update-file", help="Write/update GITIGNORE.IO section in specified file")

    # combine command
    p_combine = subparsers.add_parser("combine", help="Combine cached templates offline", parents=[common])
    p_combine.add_argument("targets", nargs="+", help="Target templates")
    p_combine.add_argument("--update-file", help="Write/update GITIGNORE.IO section in specified file")

    # refresh command
    p_refresh = subparsers.add_parser("refresh", help="Force network refresh of templates", parents=[common])
    p_refresh.add_argument("targets", nargs="*", help="Target templates (all cached if empty)")
    p_refresh.add_argument("--update-file", help="Write/update GITIGNORE.IO section in specified file")

    # check command
    p_check = subparsers.add_parser("check", help="Check staleness of cached templates", parents=[common])
    p_check.add_argument("targets", nargs="*", help="Target templates to check (all if empty)")

    # list command
    p_list = subparsers.add_parser("list", help="List available templates from gitignore.io", parents=[common])
    p_list.add_argument("--filter", help="Regex filter for template names")
    p_list.add_argument("--refresh", action="store_true", help="Force refresh list from network")

    # Allow direct targets if no subcommand provided
    if len(sys.argv) > 1 and sys.argv[1] not in ["fetch", "combine", "refresh", "check", "list", "-h", "--help"]:
        # Synthesize 'fetch' command
        args = parser.parse_args(["fetch"] + sys.argv[1:])
    else:
        args = parser.parse_args()

    if not args.command:
        parser.print_help()
        return 1

    if args.command == "fetch":
        return cmd_fetch(args)
    elif args.command == "combine":
        return cmd_combine(args)
    elif args.command == "refresh":
        return cmd_refresh(args)
    elif args.command == "check":
        return cmd_check(args)
    elif args.command == "list":
        return cmd_list(args)
    return 0


if __name__ == "__main__":
    sys.exit(main())
