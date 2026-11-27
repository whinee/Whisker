"""Automated test suite validating Docker deployment architecture, Dockerfiles, and compose configurations.

Validates deploy/Dockerfile.api, deploy/Dockerfile.ui, deploy/compose.yaml, and deploy/komodo/compose.yaml
against security invariants, network isolation, service topologies, unprivileged execution,
cap_drop: [ALL], long-syntax bind mounts, and OMV VM 300 NVMe/HDD storage tier splits.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest
import yaml  # type: ignore[import-untyped]

REPO_ROOT = Path(__file__).resolve().parent.parent
DEPLOY_DIR = REPO_ROOT / "deploy"
KOMODO_DIR = DEPLOY_DIR / "komodo"

DOCKERFILE_API = DEPLOY_DIR / "Dockerfile.api"
DOCKERFILE_UI = DEPLOY_DIR / "Dockerfile.ui"
COMPOSE_PROD = DEPLOY_DIR / "compose.yaml"
COMPOSE_KOMODO = KOMODO_DIR / "compose.yaml"

EXPECTED_SERVICES = [
    "whisker-api",
    "whisker-ui",
    "whiskerledger",
    "qdrant",
    "tei",
    "postgres",
]


@pytest.fixture(
    params=[COMPOSE_PROD, COMPOSE_KOMODO],
    ids=["deploy/compose.yaml", "deploy/komodo/compose.yaml"],
)
def compose_data(request: pytest.FixtureRequest) -> tuple[Path, dict[str, Any]]:
    """Load and parse each docker compose YAML file."""
    compose_path = request.param
    assert compose_path.exists(), f"Compose file does not exist: {compose_path}"
    with open(compose_path, encoding="utf-8") as f:
        data = yaml.safe_load(f)
    return compose_path, data


def test_dockerfiles_authoring_and_hardening() -> None:
    """Verify that deploy/Dockerfile.api and deploy/Dockerfile.ui exist and conform to standards."""
    assert DOCKERFILE_API.exists(), f"Missing {DOCKERFILE_API}"
    assert DOCKERFILE_UI.exists(), f"Missing {DOCKERFILE_UI}"

    api_content = DOCKERFILE_API.read_text(encoding="utf-8")
    assert "python:3.13-slim" in api_content, "Dockerfile.api must use python:3.13-slim"
    assert "uv" in api_content, "Dockerfile.api must install dependencies via uv"
    assert "USER" in api_content, "Dockerfile.api must specify unprivileged USER"
    assert (
        "WHISKER_UID" in api_content or "1000" in api_content
    ), "Dockerfile.api must support unprivileged UID"
    assert (
        "curl -f http://127.0.0.1:8000/api/v1/health" in api_content
    ), "Dockerfile.api must include healthcheck with /api/v1/health"

    ui_content = DOCKERFILE_UI.read_text(encoding="utf-8")
    assert "node:22-slim" in ui_content, "Dockerfile.ui must use node:22-slim"
    assert (
        "npm run build" in ui_content or "build" in ui_content
    ), "Dockerfile.ui must compile SvelteKit static/node assets"
    assert "USER" in ui_content, "Dockerfile.ui must specify unprivileged USER"


def test_complete_service_topology(compose_data: tuple[Path, dict[str, Any]]) -> None:
    """Validate that the complete 6-service topology is defined in the compose stack."""
    path, data = compose_data
    assert "services" in data, f"{path} missing 'services' key"
    services = data["services"]

    for expected_svc in EXPECTED_SERVICES:
        assert expected_svc in services, f"Service '{expected_svc}' missing from {path}"


def test_cap_drop_all_on_all_containers(
    compose_data: tuple[Path, dict[str, Any]],
) -> None:
    """Verify that cap_drop: [ALL] is enforced on all service containers without exception."""
    path, data = compose_data
    services = data.get("services", {})

    for svc_name, svc_cfg in services.items():
        cap_drop = svc_cfg.get("cap_drop", [])
        assert (
            "ALL" in cap_drop
        ), f"Service '{svc_name}' in {path} must enforce cap_drop: [ALL], found: {cap_drop}"


def test_network_isolation_and_port_exposure(
    compose_data: tuple[Path, dict[str, Any]],
) -> None:
    """Validate tiered network isolation and enforce zero host port exposure on internal backends."""
    path, data = compose_data
    networks = data.get("networks", {})

    assert (
        "whisker-internal" in networks
    ), f"{path} must define 'whisker-internal' network"
    assert (
        networks["whisker-internal"].get("internal") is True
    ), f"'whisker-internal' in {path} must have internal: true"

    services = data.get("services", {})

    for svc_name, svc_cfg in services.items():
        ports = svc_cfg.get("ports", [])
        if svc_name == "whisker-ui":
            assert (
                len(ports) > 0
            ), f"whisker-ui gateway in {path} must expose the ingress port"
        else:
            assert (
                len(ports) == 0
            ), f"Internal service '{svc_name}' in {path} must not expose host ports, found: {ports}"


def test_long_syntax_bind_mounts_safety(
    compose_data: tuple[Path, dict[str, Any]],
) -> None:
    """Ensure all bind mounts use explicit long-syntax with create_host_path: false."""
    path, data = compose_data
    services = data.get("services", {})

    for svc_name, svc_cfg in services.items():
        volumes = svc_cfg.get("volumes", [])
        for vol in volumes:
            if isinstance(vol, dict) and vol.get("type") == "bind":
                bind_opts = vol.get("bind", {})
                assert bind_opts.get("create_host_path") is False, (
                    f"Bind mount in service '{svc_name}' in {path} targeting '{vol.get('target')}' "
                    f"must set create_host_path: false"
                )


def test_healthchecks_and_api_health_endpoint(
    compose_data: tuple[Path, dict[str, Any]],
) -> None:
    """Verify healthchecks on all services, especially whisker-api with /api/v1/health."""
    path, data = compose_data
    services = data.get("services", {})

    # 1. whisker-api healthcheck
    api_svc = services.get("whisker-api", {})
    healthcheck = api_svc.get("healthcheck", {})
    test_cmd = healthcheck.get("test", [])
    test_str = " ".join(test_cmd) if isinstance(test_cmd, list) else str(test_cmd)
    assert (
        "curl -f http://127.0.0.1:8000/api/v1/health || exit 1" in test_str
        or "/api/v1/health" in test_str
    ), f"whisker-api in {path} must check http://127.0.0.1:8000/api/v1/health, got: {test_str}"

    # 2. whisker-ui healthcheck
    ui_svc = services.get("whisker-ui", {})
    ui_hc = ui_svc.get("healthcheck", {})
    ui_test = (
        " ".join(ui_hc.get("test", []))
        if isinstance(ui_hc.get("test"), list)
        else str(ui_hc.get("test"))
    )
    assert (
        "/healthz" in ui_test or "/health" in ui_test
    ), f"whisker-ui in {path} must have a valid healthcheck"


def test_omv_vm_300_volume_tier_split(
    compose_data: tuple[Path, dict[str, Any]],
) -> None:
    """Verify that volume paths support splitting NVMe (SQLite WAL / Qdrant) from secondary 1TB HDD mount."""
    path, data = compose_data
    services = data.get("services", {})

    # Fast NVMe candidate: whisker-api (SQLite WAL database path)
    api_vols = services["whisker-api"].get("volumes", [])
    api_srcs = [v["source"] for v in api_vols if isinstance(v, dict)]
    assert any(
        "DATA_DIR_API" in src or "/api" in src for src in api_srcs
    ), f"{path} whisker-api volumes must support isolated DATA_DIR_API override for NVMe placement"

    # Fast NVMe candidate: qdrant (Vector storage collection)
    qdrant_vols = services["qdrant"].get("volumes", [])
    qdrant_srcs = [v["source"] for v in qdrant_vols if isinstance(v, dict)]
    assert any(
        "DATA_DIR_QDRANT_STORAGE" in src or "storage" in src for src in qdrant_srcs
    ), f"{path} qdrant volumes must support isolated DATA_DIR_QDRANT_STORAGE override for NVMe placement"

    # Bulk HDD candidate: qdrant snapshots
    assert any(
        "DATA_DIR_QDRANT_SNAPSHOTS" in src or "snapshots" in src for src in qdrant_srcs
    ), f"{path} qdrant volumes must support isolated DATA_DIR_QDRANT_SNAPSHOTS override for HDD placement"


def test_docker_compose_cli_validation() -> None:
    """Assert valid syntax across both compose files using docker compose config CLI."""
    docker_bin = shutil.which("docker")
    if not docker_bin:
        pytest.skip("Docker CLI not available on system")

    for compose_file in (COMPOSE_PROD, COMPOSE_KOMODO):
        # Base stack validation
        res = subprocess.run(
            [docker_bin, "compose", "-f", str(compose_file), "config"],
            capture_output=True,
            text=True,
            check=False,
        )
        assert (
            res.returncode == 0
        ), f"docker compose config failed for {compose_file}: {res.stderr}"

        # Stack with postgres profile validation
        res_pg = subprocess.run(
            [
                docker_bin,
                "compose",
                "--profile",
                "postgres",
                "-f",
                str(compose_file),
                "config",
            ],
            capture_output=True,
            text=True,
            check=False,
        )
        assert (
            res_pg.returncode == 0
        ), f"docker compose config --profile postgres failed for {compose_file}: {res_pg.stderr}"


def test_environment_substitutions() -> None:
    """Verify that environment variable overrides parse cleanly without syntax errors."""
    docker_bin = shutil.which("docker")
    if not docker_bin:
        pytest.skip("Docker CLI not available on system")

    custom_env = {
        **os.environ,
        "WHISKER_PORT": "3001",
        "WHISKER_UID": "1002",
        "WHISKER_GID": "1002",
        "DATA_DIR": "/custom/whisker/data",
        "DATA_DIR_API": "/srv/fast-nvme/whisker/api",
        "DATA_DIR_QDRANT_STORAGE": "/srv/fast-nvme/whisker/qdrant/storage",
        "DATA_DIR_QDRANT_SNAPSHOTS": "/srv/bulk-hdd/whisker/qdrant/snapshots",
        "DATABASE_URL": "sqlite:////data/whisker.db",
        "WHISKER_API_KEY": "a" * 64,
        "WHISKER_SYSTEM": "P01",
    }

    res = subprocess.run(
        [docker_bin, "compose", "-f", str(COMPOSE_PROD), "config"],
        env=custom_env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert res.returncode == 0, f"Custom env substitution failed: {res.stderr}"
    assert "/srv/fast-nvme/whisker/api" in res.stdout
    assert "/srv/fast-nvme/whisker/qdrant/storage" in res.stdout
    assert "/srv/bulk-hdd/whisker/qdrant/snapshots" in res.stdout


def test_whisker_supervisor_network_connectivity() -> None:
    """Validate whisker-supervisor communicates with whisker-api over whisker-net (HOL-141)."""
    with open(COMPOSE_PROD, encoding="utf-8") as f:
        data = yaml.safe_load(f)
    services = data.get("services", {})
    assert "whisker-supervisor" in services, f"whisker-supervisor missing from {COMPOSE_PROD}"
    assert "whisker-api" in services, f"whisker-api missing from {COMPOSE_PROD}"

    supervisor_networks = services["whisker-supervisor"].get("networks", [])
    supervisor_nets = set(supervisor_networks.keys()) if isinstance(supervisor_networks, dict) else set(supervisor_networks)

    api_networks = services["whisker-api"].get("networks", {})
    api_nets = set(api_networks.keys()) if isinstance(api_networks, dict) else set(api_networks)

    assert "whisker-net" in supervisor_nets, "whisker-supervisor must be connected to whisker-net"
    assert "whisker-net" in api_nets, "whisker-api must be connected to whisker-net to communicate with supervisor"


def test_bootstrap_script_provisioning(tmp_path: Path) -> None:
    """Verify deploy/bootstrap.sh exists, is executable, and provisions directories (HOL-142)."""
    bootstrap_sh = DEPLOY_DIR / "bootstrap.sh"
    assert bootstrap_sh.exists(), f"Missing {bootstrap_sh}"
    assert os.access(bootstrap_sh, os.X_OK), f"{bootstrap_sh} is not executable"

    content = bootstrap_sh.read_text(encoding="utf-8")
    assert "set -euo pipefail" in content, "bootstrap.sh must enforce set -euo pipefail"

    test_data = tmp_path / "data"
    test_jdex = tmp_path / "jdex"
    env = {
        **os.environ,
        "DATA_DIR": str(test_data),
        "JDEX_PATH": str(test_jdex),
    }
    res = subprocess.run([str(bootstrap_sh)], env=env, capture_output=True, text=True, check=False)
    assert res.returncode == 0, f"bootstrap.sh execution failed: {res.stderr}"
    assert test_data.exists()
    assert test_jdex.exists()
    assert (test_data / "api").exists()
    assert (test_data / "memory").exists()
    assert (test_data / "whiskerledger").exists()
    assert (test_data / "qdrant" / "storage").exists()
    assert (test_data / "qdrant" / "snapshots").exists()
    assert (test_data / "tei").exists()
    assert (test_data / "postgres").exists()

