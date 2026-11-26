from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from .collision import CollisionError
from .generator import GeneratorEngine, interpolate_text
from .parser import FeatureFlagParser
from .schema import FoldHerNode, validate_template_schema
from .template import TemplateInheritanceEngine


def discover_templates(
    search_dir: Path | str = "dev/templates",
) -> list[dict[str, Any]]:
    """Discover available FoldHer templates in search_dir and subdirectories."""
    root = Path(search_dir).resolve()
    templates: list[dict[str, Any]] = []
    if not root.exists():
        return templates

    candidate_files = (
        list(root.rglob("*.json"))
        + list(root.rglob("*.yaml"))
        + list(root.rglob("*.yml"))
    )
    for file_path in candidate_files:
        if file_path.name in ("foldher.schema.json", "package.json", "tsconfig.json"):
            continue
        try:
            content = file_path.read_text(encoding="utf-8")
            if not content.strip():
                continue
            data = json.loads(content)
            if (
                isinstance(data, dict)
                and "metadata" in data
                and ("tree" in data or "extends" in data)
            ):
                meta = data.get("metadata", {})
                templates.append(
                    {
                        "slug": meta.get("slug", file_path.stem),
                        "name": meta.get("name", file_path.stem),
                        "version": meta.get("version", "1.0.0"),
                        "description": meta.get("description", ""),
                        "path": str(file_path),
                    }
                )
        except (OSError, json.JSONDecodeError, KeyError, ValueError):
            pass

    templates.sort(key=lambda t: t["slug"])
    return templates


def format_tree_ascii(
    nodes: list[FoldHerNode], eval_ctx: dict[str, Any], prefix: str = ""
) -> list[str]:
    """Generate indented ASCII preview of virtual filesystem node tree."""
    lines: list[str] = []
    total = len(nodes)
    for idx, node in enumerate(nodes):
        is_last = idx == total - 1
        connector = "└── " if is_last else "├── "
        node_name = interpolate_text(node.name, eval_ctx)
        kind_label = "/" if node.type == "directory" else ""
        lines.append(f"{prefix}{connector}{node_name}{kind_label}")
        if node.type == "directory" and node.children:
            child_prefix = prefix + ("    " if is_last else "│   ")
            lines.extend(format_tree_ascii(node.children, eval_ctx, child_prefix))
    return lines


def build_manifest(
    nodes: list[FoldHerNode], eval_ctx: dict[str, Any], parent_path: str = ""
) -> list[dict[str, Any]]:
    """Generate structured manifest of virtual filesystem paths."""
    manifest: list[dict[str, Any]] = []
    for node in nodes:
        name = interpolate_text(node.name, eval_ctx)
        rel_path = f"{parent_path}/{name}".lstrip("/")
        entry: dict[str, Any] = {
            "path": rel_path,
            "type": node.type,
            "permissions": node.permissions
            or ("0755" if node.type == "directory" or node.executable else "0644"),
        }
        manifest.append(entry)
        if node.type == "directory" and node.children:
            manifest.extend(build_manifest(node.children, eval_ctx, rel_path))
    return manifest


def run_init(
    template_path_or_id: str | Path,
    destination: str | Path,
    dry_run: bool = False,
    overwrite: bool = False,
    preset: str | None = None,
    answers: dict[str, Any] | None = None,
    output_format: str = "text",
) -> tuple[int, dict[str, Any]]:
    """Execute project initialization headless or dry-run simulation."""
    dest = Path(destination).resolve()

    # Load and validate template
    try:
        tmpl = TemplateInheritanceEngine.load_and_resolve(template_path_or_id)
        tmpl = validate_template_schema(tmpl.model_dump())
    except FileNotFoundError as err:
        return 2, {
            "status": "error",
            "error_code": "TEMPLATE_NOT_FOUND",
            "message": str(err),
        }
    except (ValueError, KeyError, TypeError, OSError) as err:
        return 2, {
            "status": "error",
            "error_code": "VALIDATION_FAILED",
            "message": str(err),
        }

    # Apply preset overrides if requested
    feature_overrides: dict[str, bool] = {}
    variable_defaults: dict[str, Any] = {}
    if preset:
        if preset not in tmpl.presets:
            return 2, {
                "status": "error",
                "error_code": "PRESET_NOT_FOUND",
                "message": f"Preset '{preset}' not found in template. Available: {list(tmpl.presets.keys())}",
            }
        p_obj = tmpl.presets[preset]
        feature_overrides.update(p_obj.feature_overrides)
        variable_defaults.update(p_obj.variable_defaults)

    var_values = dict(variable_defaults)
    if answers:
        var_values.update(answers)

    eval_ctx = FeatureFlagParser.build_eval_context(tmpl, feature_overrides, var_values)
    pruned_tree = FeatureFlagParser.prune_nodes(tmpl.tree, eval_ctx)
    manifest = build_manifest(pruned_tree, eval_ctx)

    if dry_run:
        ascii_lines = format_tree_ascii(pruned_tree, eval_ctx)
        result_payload = {
            "status": "success",
            "dry_run": True,
            "template": tmpl.metadata.slug,
            "target_directory": str(dest),
            "stats": {"total_nodes": len(manifest)},
            "manifest": manifest,
            "ascii_tree": "\n".join(ascii_lines),
        }
        return 0, result_payload

    # Scaffolding execution
    try:
        journal = GeneratorEngine.scaffold(
            tmpl,
            dest,
            feature_overrides=feature_overrides,
            variable_values=var_values,
            overwrite=overwrite,
        )
        return 0, {
            "status": "success",
            "dry_run": False,
            "template": tmpl.metadata.slug,
            "target_directory": str(dest),
            "files_written": len(journal),
            "manifest": manifest,
        }
    except CollisionError as err:
        return 3, {
            "status": "error",
            "error_code": "TARGET_CONFLICT",
            "message": str(err),
        }
    except (RuntimeError, OSError, ValueError) as err:
        return 1, {
            "status": "error",
            "error_code": "INTERNAL_ERROR",
            "message": str(err),
        }


def main(argv: list[str] | None = None) -> int:
    """Headless CLI entry point for FoldHer and lyra project init."""
    raw_args = list(argv if argv is not None else sys.argv[1:])

    # Strip optional wrapper command prefixes: 'lyra' and 'project'
    if raw_args and raw_args[0] == "lyra":
        raw_args.pop(0)
    if raw_args and raw_args[0] == "project":
        raw_args.pop(0)

    parser = argparse.ArgumentParser(
        prog="lyra project",
        description="Headless FoldHer declarative folder scaffolding CLI.",
    )
    subparsers = parser.add_subparsers(dest="subcommand", help="FoldHer subcommands")

    # init subcommand
    init_parser = subparsers.add_parser(
        "init", help="Initialize repository from template"
    )
    init_parser.add_argument(
        "template", help="Path to template file, preset name, or slug"
    )
    init_parser.add_argument("destination", help="Target destination directory")
    init_parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Simulate tree generation without writing to disk",
    )
    init_parser.add_argument(
        "--overwrite", action="store_true", help="Allow overwriting existing paths"
    )
    init_parser.add_argument(
        "--preset", default=None, help="Preset profile ID to apply"
    )
    init_parser.add_argument(
        "--answers-file", default=None, help="JSON/YAML answers file for variables"
    )
    init_parser.add_argument(
        "--answers-json", default=None, help="Inline JSON string providing answers"
    )
    init_parser.add_argument(
        "--output-format",
        choices=["text", "json"],
        default="text",
        help="Output serialization format",
    )
    init_parser.add_argument(
        "--non-interactive",
        "--batch",
        action="store_true",
        help="Disable all prompts (fail-fast)",
    )

    # list-templates subcommand
    list_parser = subparsers.add_parser(
        "list-templates", help="Discover available FoldHer templates in dev/templates/"
    )
    list_parser.add_argument(
        "--template-dir",
        default="dev/templates",
        help="Directory root to discover templates from",
    )
    list_parser.add_argument(
        "--output-format",
        choices=["text", "json"],
        default="text",
        help="Output format",
    )

    if not raw_args:
        parser.print_help()
        return 0

    args = parser.parse_args(raw_args)

    if args.subcommand == "list-templates":
        templates = discover_templates(args.template_dir)
        if args.output_format == "json":
            print(json.dumps({"templates": templates}, indent=2))
        else:
            print(f"Discovered {len(templates)} template(s) in {args.template_dir}:")
            for t in templates:
                print(f"  • {t['slug']} (v{t['version']}) - {t['name']}")
                if t["description"]:
                    print(f"    {t['description']}")
                print(f"    Path: {t['path']}")
        return 0

    if args.subcommand == "init":
        answers: dict[str, Any] = {}
        if args.answers_file:
            a_path = Path(args.answers_file)
            if a_path.exists():
                answers.update(json.loads(a_path.read_text(encoding="utf-8")))
        if args.answers_json:
            answers.update(json.loads(args.answers_json))

        exit_code, payload = run_init(
            template_path_or_id=args.template,
            destination=args.destination,
            dry_run=args.dry_run,
            overwrite=args.overwrite,
            preset=args.preset,
            answers=answers,
            output_format=args.output_format,
        )

        if args.output_format == "json":
            print(json.dumps(payload, indent=2))
        else:
            if exit_code == 0:
                if args.dry_run:
                    print(f"[DRY-RUN] Tree for {args.template} -> {args.destination}:")
                    print(payload.get("ascii_tree", ""))
                else:
                    print(
                        f"Successfully initialized project in {args.destination} ({payload.get('files_written', 0)} files written)"
                    )
            else:
                print(
                    f"Error ({payload.get('error_code', 'FAILED')}): {payload.get('message', '')}",
                    file=sys.stderr,
                )

        return exit_code

    parser.print_help()
    return 0


run_cli = main

if __name__ == "__main__":
    sys.exit(main())
