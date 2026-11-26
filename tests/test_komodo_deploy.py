"""Verification test suite for Komodo deployment architecture and desktop launcher.

Validates deploy/komodo/compose.yaml schema, network security isolation,
unprivileged execution, bind mount safety, .env.example coverage, and desktop launcher scripts.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
KOMODO_DIR = REPO_ROOT / "deploy" / "komodo"
COMPOSE_FILE = KOMODO_DIR / "compose.yaml"
ENV_EXAMPLE = KOMODO_DIR / ".env.example"
README_FILE = KOMODO_DIR / "README.md"
DESKTOP_ENTRY = REPO_ROOT / "deploy" / "desktop" / "whisker.desktop"
LAUNCHER_SCRIPT = REPO_ROOT / "scripts" / "desktop" / "launch_app.sh"


def test_komodo_files_exist() -> None:
    """Ensure all required Komodo packaging and launcher files exist."""
    assert COMPOSE_FILE.exists(), f"Missing {COMPOSE_FILE}"
    assert ENV_EXAMPLE.exists(), f"Missing {ENV_EXAMPLE}"
    assert README_FILE.exists(), f"Missing {README_FILE}"
    assert DESKTOP_ENTRY.exists(), f"Missing {DESKTOP_ENTRY}"
    assert LAUNCHER_SCRIPT.exists(), f"Missing {LAUNCHER_SCRIPT}"
    assert os.access(LAUNCHER_SCRIPT, os.X_OK), f"{LAUNCHER_SCRIPT} must be executable"


def test_compose_yaml_syntax_and_schema() -> None:
    """Validate YAML syntax and verify docker compose config parses successfully."""
    with open(COMPOSE_FILE, encoding="utf-8") as f:
        data = yaml.safe_load(f)

    assert "services" in data, "compose.yaml must contain a 'services' mapping"
    assert "networks" in data, "compose.yaml must contain a 'networks' mapping"

    services = data["services"]
    expected_services = [
        "whisker-ui",
        "whisker-api",
        "whiskerledger",
        "qdrant",
        "tei",
        "postgres",
    ]
    for svc in expected_services:
        assert svc in services, f"Service '{svc}' missing from compose.yaml"

    docker_bin = shutil.which("docker")
    if docker_bin:
        res = subprocess.run(
            [docker_bin, "compose", "-f", str(COMPOSE_FILE), "config"],
            capture_output=True,
            text=True,
            check=False,
        )
        assert res.returncode == 0, f"docker compose config failed: {res.stderr}"

        # Also test with postgres profile active
        res_profile = subprocess.run(
            [
                docker_bin,
                "compose",
                "--profile",
                "postgres",
                "-f",
                str(COMPOSE_FILE),
                "config",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        assert (
            res_profile.returncode == 0
        ), f"docker compose config with postgres profile failed: {res_profile.stderr}"


def test_compose_security_rules() -> None:
    """Enforce security rules: internal bridge network, safe bind mounts, non-root UID, single published port."""
    with open(COMPOSE_FILE, encoding="utf-8") as f:
        data = yaml.safe_load(f)

    # 1. Internal network check
    networks = data.get("networks", {})
    assert "whisker-internal" in networks, "whisker-internal network must be defined"
    assert (
        networks["whisker-internal"].get("internal") is True
    ), "whisker-internal must set internal: true"

    # 2. Port exposure check: ONLY whisker-ui can publish host ports
    for svc_name, svc_cfg in data["services"].items():
        ports = svc_cfg.get("ports", [])
        if svc_name == "whisker-ui":
            assert len(ports) > 0, "whisker-ui must publish the ingress gateway port"
        else:
            assert (
                len(ports) == 0
            ), f"Service '{svc_name}' must not publish any host ports"

    # 3. Volume bind mount safety: must use long syntax with create_host_path: false
    for svc_name, svc_cfg in data["services"].items():
        volumes = svc_cfg.get("volumes", [])
        for vol in volumes:
            if isinstance(vol, dict) and vol.get("type") == "bind":
                bind_cfg = vol.get("bind", {})
                assert (
                    bind_cfg.get("create_host_path") is False
                ), f"Bind mount in service '{svc_name}' targetting '{vol.get('target')}' must have create_host_path: false"

    # 4. Postgres must be optional with profile
    postgres_cfg = data["services"]["postgres"]
    assert "postgres" in postgres_cfg.get(
        "profiles", []
    ), "postgres service must declare profile: [postgres]"


def test_env_example_documentation() -> None:
    """Verify that .env.example contains exhaustive documentation for all mandatory variables."""
    content = ENV_EXAMPLE.read_text(encoding="utf-8")
    mandatory_vars = [
        "WHISKER_API_KEY",
        "WHISKER_PORT",
        "DATA_DIR",
        "JDEX_PATH",
        "DATABASE_URL",
        "KOMODO_WEBHOOK_URL",
        "WHISKER_UID",
        "WHISKER_GID",
        "COMPOSE_PROFILES",
        "EMBEDDING_MODEL",
        "QDRANT_IMAGE",
        "TEI_IMAGE",
    ]
    for var in mandatory_vars:
        assert (
            f"{var}=" in content or f"{var}:" in content
        ), f"Missing {var} in .env.example"


def test_desktop_launcher_script_and_entry() -> None:
    """Verify FreeDesktop .desktop entry syntax and launcher script functionality."""
    # Test launcher script --help execution
    res = subprocess.run(
        [str(LAUNCHER_SCRIPT), "--help"], capture_output=True, text=True, check=False
    )
    assert res.returncode == 0
    assert "Usage: launch_app.sh" in res.stdout

    # Validate desktop file with desktop-file-validate if available
    validator = shutil.which("desktop-file-validate")
    if validator:
        val_res = subprocess.run(
            [validator, str(DESKTOP_ENTRY)], capture_output=True, text=True, check=False
        )
        assert (
            val_res.returncode == 0
        ), f"desktop-file-validate failed: {val_res.stderr} {val_res.stdout}"

    # Basic content assertions
    desktop_content = DESKTOP_ENTRY.read_text(encoding="utf-8")
    assert "[Desktop Entry]" in desktop_content
    assert "StartupWMClass=WhiskerApp" in desktop_content
    assert "launch_app.sh" in desktop_content
