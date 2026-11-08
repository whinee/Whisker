"""Tests for configuration pipeline, recursive dictionary merging, and jsonnet deprecation."""

from __future__ import annotations

from pathlib import Path

from whisker.config_pipeline import (
    SEMANTIC_EXTENSIONS,
    deep_merge,
    ingest_directory,
    load_semantic_yaml,
    merge_semantic_configs,
)


def test_deep_merge_basic():
    """Verify recursive dictionary merging preserves non-conflicting keys and overrides scalars."""
    base = {
        "app": {"name": "Whisker", "debug": False},
        "tags": ["alpha"],
        "count": 1,
    }
    overlay = {
        "app": {"debug": True, "port": 8080},
        "count": 2,
        "extra": "new",
    }
    merged = deep_merge(base, overlay)

    assert merged["app"]["name"] == "Whisker"
    assert merged["app"]["debug"] is True
    assert merged["app"]["port"] == 8080
    assert merged["count"] == 2
    assert merged["extra"] == "new"
    # Inputs not mutated
    assert base["app"]["debug"] is False
    assert base["count"] == 1


def test_deep_merge_nested():
    """Verify deep multi-level dictionary merging."""
    base = {"a": {"b": {"c": 1, "d": 2}}}
    overlay = {"a": {"b": {"d": 20, "e": 30}}}
    merged = deep_merge(base, overlay)
    assert merged == {"a": {"b": {"c": 1, "d": 20, "e": 30}}}


def test_load_semantic_yaml(tmp_path: Path):
    """Verify loading valid YAML file."""
    p = tmp_path / "test.const.yaml"
    p.write_text("service:\n  name: whisker\n  enabled: true\n", encoding="utf-8")
    loaded = load_semantic_yaml(p)
    assert loaded == {"service": {"name": "whisker", "enabled": True}}


def test_merge_semantic_configs(tmp_path: Path):
    """Verify multi-file merge in sequence."""
    const_file = tmp_path / "app.const.yaml"
    const_file.write_text(
        "app:\n  name: Whisker\n  version: '0.1.0'\n", encoding="utf-8"
    )

    env_file = tmp_path / "app.env.yaml"
    env_file.write_text(
        "app:\n  env: test\n  version: '0.1.0-test'\n", encoding="utf-8"
    )

    merged = merge_semantic_configs(const_file, env_file)
    assert merged["app"]["name"] == "Whisker"
    assert merged["app"]["env"] == "test"
    assert merged["app"]["version"] == "0.1.0-test"


def test_ingest_directory(tmp_path: Path):
    """Verify recursive scanning and merging of semantic YAML files in directory."""
    sub = tmp_path / "sub"
    sub.mkdir()
    (sub / "01.const.yaml").write_text(
        "db:\n  host: localhost\n  port: 5432\n", encoding="utf-8"
    )
    (sub / "02.env.yaml").write_text("db:\n  port: 5433\n", encoding="utf-8")
    merged = ingest_directory(tmp_path)
    assert merged == {"db": {"host": "localhost", "port": 5433}}


def test_no_jsonnet_files_remain():
    """Verify Ground Truth #4: Zero .jsonnet and .libsonnet files exist in dev/templates/config/ and dev/values/."""
    repo_root = Path(__file__).resolve().parent.parent
    dev_templates_config = repo_root / "dev" / "templates" / "config"
    dev_values = repo_root / "dev" / "values"

    forbidden_templates = list(dev_templates_config.glob("*.jsonnet")) + list(
        dev_templates_config.glob("*.libsonnet")
    )
    forbidden_values = list(dev_values.rglob("*.jsonnet")) + list(
        dev_values.rglob("*.libsonnet")
    )

    assert (
        len(forbidden_templates) == 0
    ), f"Found jsonnet files in dev/templates/config: {forbidden_templates}"
    assert (
        len(forbidden_values) == 0
    ), f"Found jsonnet files in dev/values: {forbidden_values}"


def test_semantic_yaml_files_present():
    """Verify multi-part semantic YAML files exist in dev/templates/config/ and dev/values/."""
    repo_root = Path(__file__).resolve().parent.parent
    dev_templates_config = repo_root / "dev" / "templates" / "config"
    dev_values = repo_root / "dev" / "values"

    template_yamls = [
        p.name
        for p in dev_templates_config.iterdir()
        if any(p.name.endswith(ext) for ext in SEMANTIC_EXTENSIONS)
    ]
    assert "app_variables.const.yaml" in template_yamls
    assert "app_config_template.schema.yaml" in template_yamls
    assert "app_cli.const.yaml" in template_yamls

    dep_yamls = [
        p.name
        for p in (dev_values / "dependencies").iterdir()
        if any(p.name.endswith(ext) for ext in SEMANTIC_EXTENSIONS)
    ]
    assert "main.const.yaml" in dep_yamls

    dependent_yamls = [
        p.name
        for p in (dev_values / "dependents").iterdir()
        if any(p.name.endswith(ext) for ext in SEMANTIC_EXTENSIONS)
    ]
    assert "build.env.yaml" in dependent_yamls
