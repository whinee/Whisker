"""VSIX Extension Sideloader for embedded Code-OSS and openvscode-server."""

from __future__ import annotations

import io
import json
import os
import shutil
import subprocess
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

DEFAULT_EXTENSIONS_DIR = Path.home() / ".local" / "share" / "whisker" / "extensions"
MARKETPLACE_VSIX_URL = "https://marketplace.visualstudio.com/_apis/public/gallery/publishers/{publisher}/vsextensions/{extension}/{version}/vspackage"
OPENVSX_METADATA_URL = "https://open-vsx.org/api/{publisher}/{extension}"


def parse_extension_id(extension_id: str) -> tuple[str, str]:
    """Parse publisher and extension name from an identifier string (e.g. 'ms-python.python')."""
    cleaned = extension_id.strip()
    if "." not in cleaned:
        raise ValueError(
            f"Invalid extension ID format '{extension_id}'. Expected 'publisher.extension_name'."
        )
    publisher, _, extension = cleaned.partition(".")
    if not publisher or not extension:
        raise ValueError(
            f"Invalid extension ID format '{extension_id}'. Expected 'publisher.extension_name'."
        )
    return publisher, extension


def resolve_extensions_dir(custom_dir: Path | str | None = None) -> Path:
    """Resolve target extensions directory from arguments, environment, or default path."""
    if custom_dir:
        target = Path(custom_dir).expanduser().resolve()
    elif "WHISKER_EXTENSIONS_DIR" in os.environ:
        target = Path(os.environ["WHISKER_EXTENSIONS_DIR"]).expanduser().resolve()
    else:
        target = DEFAULT_EXTENSIONS_DIR
    target.mkdir(parents=True, exist_ok=True)
    return target


def resolve_inherited_env(workspace_path: Path | str) -> dict[str, str]:
    """Resolve terminal environment inheriting active direnv exports and uv virtual environment."""
    workspace = Path(workspace_path).resolve()
    inherited = dict(os.environ)

    # 1. Virtual Environment (.venv) inheritance
    venv_dir = workspace / ".venv"
    if venv_dir.is_dir():
        inherited["VIRTUAL_ENV"] = str(venv_dir)
        inherited["UV_PROJECT_ENVIRONMENT"] = str(venv_dir)
        venv_bin = venv_dir / "bin"
        if venv_bin.is_dir():
            inherited["PATH"] = f"{venv_bin}:{inherited.get('PATH', '')}"

    # 2. Direnv export inheritance
    envrc_path = workspace / ".envrc"
    if envrc_path.is_file():
        try:
            res = subprocess.run(
                ["direnv", "export", "json"],
                cwd=str(workspace),
                capture_output=True,
                text=True,
                timeout=3,
                check=False,
            )
            if res.returncode == 0 and res.stdout.strip():
                direnv_vars = json.loads(res.stdout)
                inherited.update(direnv_vars)
        except (subprocess.SubprocessError, json.JSONDecodeError, FileNotFoundError):
            pass

    # 3. Extra user tool paths (~/.local/bin, ~/.cargo/bin)
    user_home = Path.home()
    extra_paths = [str(user_home / ".local" / "bin"), str(user_home / ".cargo" / "bin")]
    existing_extras = [p for p in extra_paths if Path(p).is_dir()]
    if existing_extras:
        inherited["PATH"] = f"{':'.join(existing_extras)}:{inherited.get('PATH', '')}"

    return inherited


def fetch_vsix_payload(
    publisher: str, extension: str, version: str = "latest"
) -> bytes:
    """Download .vsix package bytes from Visual Studio Marketplace or OpenVSX fallback."""
    url = MARKETPLACE_VSIX_URL.format(
        publisher=publisher, extension=extension, version=version
    )
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Whisker-Desktop-Sideloader/0.1.0",
            "Accept": "application/octet-stream, application/zip",
        },
    )

    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.read()  # type: ignore[no-any-return]
    except urllib.error.HTTPError as err:
        if err.code == 404:
            # Fallback to OpenVSX download URL
            openvsx_url = f"https://open-vsx.org/api/{publisher}/{extension}/latest/file/{publisher}.{extension}.vsix"
            fallback_req = urllib.request.Request(
                openvsx_url, headers={"User-Agent": "Whisker-Desktop-Sideloader/0.1.0"}
            )
            with urllib.request.urlopen(fallback_req, timeout=30) as resp:
                return resp.read()  # type: ignore[no-any-return]
        raise


def extract_vsix_package(vsix_bytes: bytes, target_dir: Path) -> Path:
    """Unpack a .vsix zip archive and install the contained extension/ directory."""
    with zipfile.ZipFile(io.BytesIO(vsix_bytes)) as zf:
        # Validate that package.json exists in package archive
        pkg_json_name = None
        for name in zf.namelist():
            if name == "extension/package.json":
                pkg_json_name = name
                break

        if pkg_json_name:
            with zf.open(pkg_json_name) as f:
                json.load(f)

        # Create versioned extension directory
        install_path = target_dir
        if install_path.exists():
            shutil.rmtree(install_path)
        install_path.mkdir(parents=True, exist_ok=True)

        # Extract only items located in extension/ directory
        for member in zf.infolist():
            if member.filename.startswith("extension/"):
                relative_path = member.filename[len("extension/") :]
                if not relative_path:
                    continue
                dest_path = install_path / relative_path
                if member.is_dir():
                    dest_path.mkdir(parents=True, exist_ok=True)
                else:
                    dest_path.parent.mkdir(parents=True, exist_ok=True)
                    with zf.open(member) as src_file, open(dest_path, "wb") as dst_file:
                        shutil.copyfileobj(src_file, dst_file)

        return install_path


def install_vsix(
    extension_id: str,
    extensions_dir: Path | str | None = None,
    version: str = "latest",
    dry_run: bool = False,
) -> Path:
    """Download and install a VS Code Marketplace .vsix extension into local extensions directory."""
    publisher, extension = parse_extension_id(extension_id)
    target_base = resolve_extensions_dir(extensions_dir)
    target_install = target_base / f"{publisher}.{extension}"

    if dry_run:
        return target_install

    # Check if host has native openvscode-server or code CLI capable of installing directly
    cli_installed = False
    for cli_cmd in ["openvscode-server", "code-server"]:
        cli_bin = shutil.which(cli_cmd)
        if cli_bin:
            try:
                res = subprocess.run(
                    [cli_bin, "--install-extension", extension_id],
                    capture_output=True,
                    text=True,
                    timeout=30,
                    check=False,
                )
                if res.returncode == 0:
                    cli_installed = True
                    break
            except (subprocess.SubprocessError, FileNotFoundError):
                pass

    if not cli_installed:
        # Download and extract directly into target directory
        vsix_data = fetch_vsix_payload(publisher, extension, version)
        extract_vsix_package(vsix_data, target_install)

    return target_install
