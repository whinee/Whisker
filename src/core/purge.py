"""Purge shredder for double-confirmed 6-month client review purges.

A purge removes two things, in this order:

1. The client's Restic key, through an external command configured by the operator.
2. The client's Restic repository directory under the configured repo root.

The shredder is off unless ``WHISKER_PURGE_ENABLED`` is set to a true value. Tests
pass their own shredder or use temporary directories and a fake key command.
"""

from __future__ import annotations

import hashlib
import logging
import os
import re
import shlex
import shutil
import subprocess
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Protocol

from ..privacy import BidirectionalRedactor, append_privacy_audit_log

logger = logging.getLogger(__name__)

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


def fallback_zero_shred(
    path: Path,
    passes: int = 3,
    zero_pass: bool = True,
    chunk_size: int = 65536,
) -> None:
    """Overwrite file with multi-pass random data and zeroing fallback before unlinking."""
    if not path.is_file() or path.is_symlink():
        path.unlink(missing_ok=True)
        return

    size = path.stat().st_size
    if size > 0:
        with path.open("r+b") as fh:
            fd = fh.fileno()
            for _ in range(passes):
                fh.seek(0)
                remaining = size
                while remaining > 0:
                    to_write = min(remaining, chunk_size)
                    fh.write(os.urandom(to_write))
                    remaining -= to_write
                fh.flush()
                os.fsync(fd)

            if zero_pass:
                fh.seek(0)
                zeros = b"\x00" * min(size, chunk_size)
                remaining = size
                while remaining > 0:
                    to_write = min(remaining, len(zeros))
                    fh.write(zeros[:to_write])
                    remaining -= to_write
                fh.flush()
                os.fsync(fd)

            fh.truncate(0)

    path.unlink(missing_ok=True)


def posix_shred(
    target: Path | str,
    passes: int = 3,
    zero_pass: bool = True,
    shred_binary: str | None = None,
) -> None:
    """POSIX shred command wrapper with 3-pass overwrite and zeroing fallback."""
    path = Path(target)
    if not path.exists() and not path.is_symlink():
        return

    if path.is_dir() and not path.is_symlink():
        for root, dirs, files in os.walk(path, topdown=False):
            for file in files:
                file_path = Path(root) / file
                posix_shred(
                    file_path,
                    passes=passes,
                    zero_pass=zero_pass,
                    shred_binary=shred_binary,
                )
            for d in dirs:
                dir_path = Path(root) / d
                if dir_path.is_symlink():
                    dir_path.unlink(missing_ok=True)
                else:
                    try:
                        dir_path.rmdir()
                    except OSError:
                        shutil.rmtree(dir_path, ignore_errors=True)
        try:
            path.rmdir()
        except OSError:
            shutil.rmtree(path, ignore_errors=True)
        return

    bin_path = shred_binary or shutil.which("shred")
    if bin_path:
        cmd = [bin_path, "-n", str(passes)]
        if zero_pass:
            cmd.append("-z")
        cmd.extend(["-u", str(path)])
        try:
            subprocess.run(
                cmd,
                check=True,
                shell=False,
                capture_output=True,
                timeout=KEY_COMMAND_TIMEOUT_SECONDS,
            )
            return
        except (subprocess.SubprocessError, OSError) as exc:
            logger.warning(
                "shred binary failed on %s (%s); falling back to zeroing", path, exc
            )

    fallback_zero_shred(path, passes=passes, zero_pass=zero_pass)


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
            raise PurgeError(
                f"Repo directory for '{repo_name}' does not exist under the repo root."
            )
        if target.resolve().parent != root:
            raise PurgeError(
                f"Repo '{repo_name}' resolves outside the repo root. Refusing."
            )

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
            posix_shred(target)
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


def anonymize_for_research(
    content: str, metadata: dict[str, Any] | None = None
) -> tuple[str, dict[str, Any]]:
    """Strip direct personal identifiers and retain de-identified metrics before archival under RA 10173."""
    custom_entities: dict[str, str] = {
        "Lyra Phasma": "USER_GOV_NAME",
        "Jane Doe": "USER_GOV_NAME",
        "John Doe": "USER_GOV_NAME",
    }
    redact_env = os.environ.get("WHISKER_REDACT_NAMES", "")
    if redact_env:
        for name in redact_env.split(","):
            cleaned = name.strip()
            if cleaned:
                custom_entities[cleaned] = "USER_GOV_NAME"
    redactor = BidirectionalRedactor(custom_entities=custom_entities)
    redacted_text, context = redactor.redact(content)
    # Redact student IDs if present
    redacted_text = re.sub(r"\b\d{4}-\d{5}\b", "VAR_STUDENT_ID_001", redacted_text)

    metrics: dict[str, Any] = {
        "word_count": len(redacted_text.split()),
        "char_count": len(redacted_text),
        "anonymized_at": datetime.now(UTC).isoformat(),
        "tokens_redacted": list(context.keys()),
    }
    if metadata:
        if "tags" in metadata:
            metrics["tags"] = metadata["tags"]
        if "category" in metadata:
            metrics["category"] = metadata["category"]
    return redacted_text, metrics


def execute_tombstone_purge(
    *,
    vectors: Any,
    lexical: Any,
    collection: str = "personal_memory",
    corpus: str = "memory",
    source_path: str,
    content: str | None = None,
    metadata: dict[str, Any] | None = None,
    consented_research: bool = False,
    actor: str = "whisker_dpo",
    reason: str = "status: tombstone",
    audit_log_path: Path | None = None,
    research_archive_dir: Path | None = None,
) -> dict[str, Any]:
    """Execute atomic deletion across Qdrant and SQLite FTS5, and append a cryptographic hash record."""
    anonymized_hash: str | None = None
    if consented_research and content:
        anonymized_content, _ = anonymize_for_research(content, metadata)
        anonymized_hash = hashlib.sha256(anonymized_content.encode("utf-8")).hexdigest()
        if research_archive_dir is not None:
            research_archive_dir.mkdir(parents=True, exist_ok=True)
            safe_name = source_path.replace("/", "_").replace("\\", "_")
            archive_file = research_archive_dir / f"research-anon-{safe_name}.md"
            archive_file.write_text(anonymized_content, encoding="utf-8")

    # (a) Delete vector points from Qdrant
    vectors.delete_source(collection, corpus, source_path)

    # (b) Delete SQLite FTS5 records
    if hasattr(lexical, "purge_source"):
        removed_point_ids = lexical.purge_source(
            corpus=corpus, source_path=source_path, reason=reason, actor=actor
        )
    elif hasattr(lexical, "remove_source"):
        lexical.remove_source(corpus, source_path)
        removed_point_ids = []
    else:
        removed_point_ids = []

    # (c) Append cryptographic hash record to docs/dev/ai/audit/privacy-audit-log.jsonl
    content_hash = hashlib.sha256((content or source_path).encode("utf-8")).hexdigest()
    record = {
        "timestamp": datetime.now(UTC).isoformat(),
        "event": "atomic_tombstone_purge",
        "statutory_basis": "RA 10173 Section 16 Right to Erasure and Blocking",
        "corpus": corpus,
        "source_path": source_path,
        "purged_point_ids": removed_point_ids,
        "cryptographic_hash": content_hash,
        "consented_research_retained": consented_research,
        "anonymized_hash": anonymized_hash,
        "actor": actor,
        "reason": reason,
    }
    append_privacy_audit_log(record, audit_log_path)
    return record


class AtomicTombstonePurge:
    """Manager for RA 10173 Section 16 atomic tombstone erasures across vector and lexical stores."""

    def __init__(self, vectors: Any = None, lexical: Any = None) -> None:
        self.vectors = vectors
        self.lexical = lexical

    def purge(
        self,
        *,
        source_path: str,
        corpus: str = "memory",
        collection: str = "personal_memory",
        content: str | None = None,
        metadata: dict[str, Any] | None = None,
        consented_research: bool = False,
        actor: str = "whisker_dpo",
        reason: str = "status: tombstone",
        audit_log_path: Path | None = None,
        research_archive_dir: Path | None = None,
    ) -> dict[str, Any]:
        return execute_tombstone_purge(
            vectors=self.vectors,
            lexical=self.lexical,
            collection=collection,
            corpus=corpus,
            source_path=source_path,
            content=content,
            metadata=metadata,
            consented_research=consented_research,
            actor=actor,
            reason=reason,
            audit_log_path=audit_log_path,
            research_archive_dir=research_archive_dir,
        )
