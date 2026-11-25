#!/usr/bin/env python3
"""Query the Master Specification (MASTER-SPEC.md) routing table and sections."""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SPECS_DIR = ROOT / "docs" / "version" / "unreleased" / "dev" / "specifications"
MASTER = SPECS_DIR / "MASTER-SPEC.md"


def load_routes():
    if not MASTER.exists():
        print(f"MASTER-SPEC.md not found at {MASTER}", file=sys.stderr)
        sys.exit(1)
    lines = MASTER.read_text(encoding="utf-8").splitlines()
    try:
        start = lines.index("```json") + 1
        end = lines.index("```", start)
        data = json.loads("\n".join(lines[start:end]))
        return lines, data.get("routes", [])
    except Exception as e:
        print(f"Failed to parse routing table: {e}", file=sys.stderr)
        sys.exit(1)


def main():
    parser = argparse.ArgumentParser(description="Query MASTER-SPEC.md routing table and sections")
    parser.add_argument("--routes", action="store_true", help="Print all specification routes, domains, and line ranges")
    parser.add_argument("--domain", type=str, help="Print the exact specification text for a domain")
    parser.add_argument("--find", type=str, help="Search routing table titles and domains for keywords")
    args = parser.parse_args()

    lines, routes = load_routes()

    if args.routes:
        print(f"=== MASTER-SPEC Routing Table ({len(routes)} sections) ===\n")
        for r in routes:
            print(f"{r['domain']:32} lines {r['start_line']:5}-{r['end_line']:5} : {r['title']}")
        return

    if args.domain:
        matched = [r for r in routes if r['domain'].lower() == args.domain.lower()]
        if not matched:
            print(f"Domain {args.domain!r}notfoundinMASTER-SPEC.",file=sys.stderr)
            sys.exit(1)
        min_line = min(r['start_line'] for r in matched)
        max_line = max(r['end_line'] for r in matched)
        print("\n".join(lines[min_line - 1 : max_line]))
        return

    if args.find:
        term = args.find.lower()
        found = [r for r in routes if term in r['title'].lower() or term in r['domain'].lower()]
        print(f"Found {len(found)} matching sections in MASTER-SPEC.md for {args.find!r}:\n")
        for r in found:
            print(f"  [{r['domain']}] lines {r['start_line']}-{r['end_line']}: {r['title']} (#{r['anchor']})")
        return

    parser.print_help()


if __name__ == "__main__":
    main()
