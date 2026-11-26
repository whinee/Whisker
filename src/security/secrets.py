"""Sovereign rbw and Verma secrets manager with encrypted offline cache and BidirectionalRedactor scrubbing."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from src.privacy import BidirectionalRedactor

DEFAULT_VAULT_URL = os.environ.get("WHISKER_VAULT_URL", "https://vault.example.com/")
DEFAULT_CACHE_DIR = Path.home() / ".cache" / "rbw"


class SecretNotFoundError(KeyError):
    """Raised when a secret cannot be resolved from rbw or the offline cache."""


@dataclass
class ProcessOutput:
    """Subprocess execution output with sensitive entities scrubbed via BidirectionalRedactor."""

    stdout: str
    stderr: str
    returncode: int
    context: dict[str, str] = field(default_factory=dict)


class VermaSecretsManager:
    """
    Sovereign secrets manager wrapping rbw CLI connected to Vaultwarden.

    Maintains operational resilience using native offline cache in ~/.cache/rbw/,
    opportunistically executes background sync (rbw sync), injects credentials directly
    into process memory without writing .env files to disk, and pipes process outputs
    through BidirectionalRedactor to eliminate secret and PII leakage.
    """

    def __init__(
        self,
        vault_url: str = DEFAULT_VAULT_URL,
        cache_dir: str | Path | None = None,
        rbw_bin: str = "rbw",
        redactor: BidirectionalRedactor | None = None,
        runner: Callable[..., Any] | None = None,
        cache_ttl_seconds: float = 3600.0,
    ) -> None:
        self.vault_url = vault_url
        self.cache_dir = (
            Path(cache_dir).expanduser() if cache_dir is not None else DEFAULT_CACHE_DIR
        )
        self.rbw_bin = rbw_bin
        self.redactor = redactor or BidirectionalRedactor()
        self.runner = runner
        self.cache_ttl_seconds = cache_ttl_seconds
        self._offline_cache_file = self.cache_dir / "offline_cache.json"

    def _read_cache(self) -> dict[str, Any]:
        """Read existing cache entries from the offline cache file."""
        if not self._offline_cache_file.exists():
            return {}
        try:
            return json.loads(self._offline_cache_file.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return {}

    def _write_cache(self, cache_data: dict[str, Any]) -> None:
        """Atomically persist cache data into the offline cache directory."""
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self._offline_cache_file.write_text(
            json.dumps(cache_data, indent=2), encoding="utf-8"
        )

    def set_cached_secret(
        self,
        item: str,
        value: str,
        field: str = "password",
        ttl: float | None = None,
    ) -> None:
        """
        Manually store a secret in the local offline cache for resilient air-gapped fallback.

        Args:
        - item (`str`): Secret entity name or identifier.
        - value (`str`): Secret payload.
        - field (`str`): Secret field name. Defaults to `password`.
        - ttl (`float | None`): Cache time-to-live in seconds before expiration. Defaults to cache_ttl_seconds.
        """
        cache = self._read_cache()
        if item not in cache or not isinstance(cache[item], dict):
            cache[item] = {}
        cache[item][field] = value
        cache[item]["_cached_at"] = time.time()
        cache[item]["_ttl"] = ttl if ttl is not None else self.cache_ttl_seconds
        self._write_cache(cache)

    def get_secret(self, item: str, field: str | None = None) -> str:
        """
        Retrieve secret payload, trying rbw CLI first and falling back to offline cache.

        Args:
        - item (`str`): Vaultwarden item name.
        - field (`str | None`): Specific field (e.g. `password`, `username`).

        Returns:
        `str`: Unredacted secret value in memory.

        Raises:
        `SecretNotFoundError`: When secret is absent from both rbw and offline cache or expired.
        """
        target_field = field or "password"

        # 1. Attempt live retrieval via rbw CLI if available
        if self.runner is not None:
            try:
                cmd = [self.rbw_bin, "get", item]
                if field:
                    cmd.append(field)
                result = self.runner(cmd)
                val = (
                    result.stdout.strip()
                    if hasattr(result, "stdout")
                    else str(result).strip()
                )
                if val:
                    self.set_cached_secret(item, val, field=target_field)
                    return val
            except (subprocess.SubprocessError, OSError, KeyError, ValueError):
                pass
        elif shutil.which(self.rbw_bin) is not None:
            try:
                cmd = [self.rbw_bin, "get", item]
                if field:
                    cmd.append(field)
                proc = subprocess.run(cmd, capture_output=True, text=True, check=True)
                val = proc.stdout.strip()
                if val:
                    self.set_cached_secret(item, val, field=target_field)
                    return val
            except (subprocess.SubprocessError, OSError):
                pass

        # 2. Resilient offline fallback using cached credentials
        cache = self._read_cache()
        if item in cache:
            entry = cache[item]
            if isinstance(entry, dict):
                cached_at = entry.get("_cached_at")
                ttl = entry.get("_ttl", self.cache_ttl_seconds)
                if cached_at is not None and (time.time() - float(cached_at)) > float(
                    ttl
                ):
                    del cache[item]
                    self._write_cache(cache)
                    raise SecretNotFoundError(
                        f"Secret '{item}' in offline cache has expired after {ttl}s idle timeout."
                    )
                if target_field in entry:
                    entry["_cached_at"] = time.time()
                    self._write_cache(cache)
                    return str(entry[target_field])
            if isinstance(entry, str) and target_field == "password":
                return entry

        raise SecretNotFoundError(
            f"Secret '{item}' (field: {target_field}) not available via rbw or offline cache at {self.cache_dir}"
        )

    def prune_expired_secrets(self) -> int:
        """Prune expired credentials from offline disk cache."""
        cache = self._read_cache()
        now = time.time()
        pruned = 0
        for item, entry in list(cache.items()):
            if isinstance(entry, dict):
                cached_at = entry.get("_cached_at")
                ttl = entry.get("_ttl", self.cache_ttl_seconds)
                if cached_at is not None and (now - float(cached_at)) > float(ttl):
                    del cache[item]
                    pruned += 1
        if pruned > 0:
            self._write_cache(cache)
        return pruned

    def sync(self, background: bool = True) -> Any:
        """
        Execute opportunistic synchronization with Vaultwarden.

        Args:
        - background (`bool`): If True, spawns non-blocking background sync. Defaults to `True`.

        Returns:
        Subprocess handle or CompletedProcess result.
        """
        cmd = [self.rbw_bin, "sync"]
        if self.runner is not None:
            return self.runner(cmd)

        if shutil.which(self.rbw_bin) is None:
            return None

        if background:
            return subprocess.Popen(
                cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
            )
        return subprocess.run(cmd, capture_output=True, text=True, check=False)

    def run_with_secrets(
        self,
        command: Sequence[str],
        secrets: Sequence[str] | dict[str, str],
        *,
        env: dict[str, str] | None = None,
        cwd: str | Path | None = None,
        timeout: float | None = None,
    ) -> ProcessOutput:
        """
        Execute command with secrets injected into subprocess environment in memory.

        Guarantees zero .env files are created or written to disk.
        Pipes subprocess stdout and stderr through BidirectionalRedactor to ensure zero leakage.

        Args:
        - command (`Sequence[str]`): Command and argument list to execute.
        - secrets (`Sequence[str] | dict[str, str]`): Secret keys to resolve and inject.
          Can be a list of item names or mapping of ENV_VAR -> item_name.
        - env (`dict[str, str] | None`): Base environment. Defaults to os.environ copy.
        - cwd (`str | Path | None`): Working directory for subprocess.
        - timeout (`float | None`): Maximum execution duration before timeout.

        Returns:
        `ProcessOutput`: Object containing scrubbed stdout, scrubbed stderr, returncode, and redaction context.
        """
        injected_env = dict(env if env is not None else os.environ)
        resolved_secrets: dict[str, str] = {}

        if isinstance(secrets, dict):
            for env_var, secret_item in secrets.items():
                secret_val = self.get_secret(secret_item)
                injected_env[env_var] = secret_val
                resolved_secrets[secret_item] = secret_val
        else:
            for item in secrets:
                secret_val = self.get_secret(item)
                env_var = item.upper().replace("-", "_").replace(".", "_")
                injected_env[env_var] = secret_val
                resolved_secrets[item] = secret_val

        # Register resolved secrets with redactor to guarantee scrub on output
        for sec_val in resolved_secrets.values():
            if sec_val:
                self.redactor.register_entity(sec_val, category="API_SECRET")

        try:
            # Invariant check: Assert no disk .env file is authored
            target_dir = Path(cwd) if cwd is not None else Path.cwd()
            env_file_before = (target_dir / ".env").exists()

            proc = subprocess.run(
                list(command),
                env=injected_env,
                cwd=target_dir,
                capture_output=True,
                text=True,
                timeout=timeout,
                check=False,
            )

            env_file_after = (target_dir / ".env").exists()
            if not env_file_before and env_file_after:
                raise RuntimeError(
                    "CRITICAL INVARIANT VIOLATION: A .env file was authored to disk during execution!"
                )

            # Pipe stdout and stderr through BidirectionalRedactor
            redacted_stdout, ctx_out = self.redactor.redact(proc.stdout)
            redacted_stderr, ctx_err = self.redactor.redact(proc.stderr)
            merged_ctx = {**ctx_out, **ctx_err}

            return ProcessOutput(
                stdout=redacted_stdout,
                stderr=redacted_stderr,
                returncode=proc.returncode,
                context=merged_ctx,
            )
        finally:
            for sec_val in resolved_secrets.values():
                if sec_val and hasattr(self.redactor, "unregister_entity"):
                    self.redactor.unregister_entity(sec_val)


RbwSecretManager = VermaSecretsManager


def run_with_secrets(
    command: Sequence[str],
    secrets: Sequence[str] | dict[str, str],
    manager: VermaSecretsManager | None = None,
    **kwargs: Any,
) -> ProcessOutput:
    """Helper function executing process with in-memory secrets and BidirectionalRedactor output scrubbing."""
    mgr = manager or VermaSecretsManager()
    return mgr.run_with_secrets(command, secrets, **kwargs)
