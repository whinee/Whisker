"""Whisker IDE and embedded Code-OSS integration package."""

from .sideloader import (
    DEFAULT_EXTENSIONS_DIR,
    extract_vsix_package,
    fetch_vsix_payload,
    install_vsix,
    parse_extension_id,
    resolve_extensions_dir,
    resolve_inherited_env,
)

__all__ = [
    "DEFAULT_EXTENSIONS_DIR",
    "extract_vsix_package",
    "fetch_vsix_payload",
    "install_vsix",
    "parse_extension_id",
    "resolve_extensions_dir",
    "resolve_inherited_env",
]
