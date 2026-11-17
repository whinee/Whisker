"""Purge shredder for double-confirmed 6-month client review purges.

A purge removes two things, in this order:

1. The client's Restic key, through an external command configured by the operator.
2. The client's Restic repository directory under the configured repo root.

The shredder is off unless ``WHISKER_PURGE_ENABLED`` is set to a true value. Tests
pass their own shredder or use temporary directories and a fake key command.
"""

from __future__ import annotations

import os
import re
import shlex
import shutil
import subprocess
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

REPO_SLUG_PATTERN = re.compile(r"[a-z0-9][a-z0-9._-]{0,127}")
TRUE_VALUES: frozenset[str] = frozenset({"1", "true", "yes", "on"})
KEY_COMMAND_TIMEOUT_SECONDS = 60


class PurgeError(RuntimeError):
    """A purge step failed. Nothing after the failed step ran."""


def validate_repo_slug(name: str) -> str:
    """Return the repo name when it is a plain slug, otherwise raise ValueError."""
    if not REPO_SLUG_PATTERN.fullmatch(name) or ".." in name:
        raise ValueError(
            f"Invalid repo name '{name}'. Use lowercase letters, digits, '.', '_' or '-'."
        )
    return name


class PurgeShredder(Protocol):
    """Destroys one client repository. Raises PurgeError when any step fails."""

    def shred(self, repo_name: str) -> None: ...


@dataclass(frozen=True)
class ResticPurgeShredder:
    """Deletes the client key with an external command, then removes the repo directory.

    ``key_delete_argv`` runs without a shell. The repo name is appended as the last
    argument. The repo directory is removed only after the key command succeeds.
    """

    repo_root: Path
    key_delete_argv: tuple[str, ...]

    def shred(self, repo_name: str) -> None:
        validate_repo_slug(repo_name)
        root = self.repo_root.resolve()
        target = root / repo_name
        if target.is_symlink() or not target.is_dir():
            raise PurgeError(f"Repo directory for '{repo_name}' does not exist under the repo root.")
        if target.resolve().parent != root:
            raise PurgeError(f"Repo '{repo_name}' resolves outside the repo root. Refusing.")

        try:
            subprocess.run(
                [*self.key_delete_argv, repo_name],
                check=True,
                shell=False,
                timeout=KEY_COMMAND_TIMEOUT_SECONDS,
                capture_output=True,
            )
        except (subprocess.SubprocessError, OSError) as exc:
            raise PurgeError(f"Key deletion failed for '{repo_name}': {exc}") from exc

        try:
            shutil.rmtree(target)
        except OSError as exc:
            raise PurgeError(f"Repo removal failed for '{repo_name}': {exc}") from exc


def purge_shredder_from_env(
    environ: Mapping[str, str] | None = None,
) -> PurgeShredder | None:
    """Build the shredder from env, or return None when purges are disabled.

    Required when enabled:
    - ``WHISKER_RESTIC_REPO_ROOT``: directory holding one subdirectory per client repo.
    - ``WHISKER_VAULTWARDEN_KEY_DELETE_CMD``: command that deletes the client key, for
      example ``/usr/local/bin/vw-delete-key``. It is split with shlex and run without a shell.
    """
    env = os.environ if environ is None else environ
    if env.get("WHISKER_PURGE_ENABLED", "").strip().lower() not in TRUE_VALUES:
        return None

    repo_root = env.get("WHISKER_RESTIC_REPO_ROOT", "").strip()
    key_cmd = env.get("WHISKER_VAULTWARDEN_KEY_DELETE_CMD", "").strip()
    if not repo_root or not key_cmd:
        raise RuntimeError(
            "WHISKER_PURGE_ENABLED requires WHISKER_RESTIC_REPO_ROOT and "
            "WHISKER_VAULTWARDEN_KEY_DELETE_CMD."
        )
    return ResticPurgeShredder(
        repo_root=Path(repo_root),
        key_delete_argv=tuple(shlex.split(key_cmd)),
    )
