from __future__ import annotations

import io
import os
import stat
import zipfile
from pathlib import Path
from typing import Any

from .generator import interpolate_text
from .parser import FeatureFlagParser
from .schema import FoldHerNode, FoldHerProjectTemplate


class ZipPackager:
    """In-memory zip packager and streaming decompression verifier for FoldHer projects."""

    @classmethod
    def generate_zip(
        cls,
        template: FoldHerProjectTemplate,
        feature_overrides: dict[str, bool] | None = None,
        variable_values: dict[str, Any] | None = None,
        root_dir: str | None = None,
    ) -> bytes:
        eval_ctx = FeatureFlagParser.build_eval_context(
            template, feature_overrides, variable_values
        )
        pruned_tree = FeatureFlagParser.prune_nodes(template.tree, eval_ctx)
        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            cls._write_zip_nodes(zf, pruned_tree, eval_ctx, root_dir or "")
        return buffer.getvalue()

    generate_bundle = generate_zip

    @classmethod
    def _sanitize_path(cls, path: str) -> str:
        normalized = path.replace("\\", "/")
        parts = [p for p in normalized.split("/") if p and p != ".." and p != "."]
        return "/".join(parts)

    @classmethod
    def _write_zip_nodes(
        cls,
        zf: zipfile.ZipFile,
        nodes: list[FoldHerNode],
        eval_ctx: dict[str, Any],
        parent_path: str,
    ) -> None:
        for node in nodes:
            node_name = interpolate_text(node.name, eval_ctx)
            raw_path = f"{parent_path}/{node_name}" if parent_path else node_name
            rel_path = cls._sanitize_path(raw_path)
            if not rel_path:
                continue

            if node.type == "directory":
                dir_entry = rel_path.rstrip("/") + "/"
                zinfo = zipfile.ZipInfo(dir_entry)
                zinfo.create_system = 3
                perm = int(node.permissions, 8) if node.permissions else 0o755
                zinfo.external_attr = (stat.S_IFDIR | perm) << 16
                zf.writestr(zinfo, b"")

                if node.children:
                    cls._write_zip_nodes(zf, node.children, eval_ctx, rel_path)

            elif node.type == "file":
                zinfo = zipfile.ZipInfo(rel_path)
                zinfo.create_system = 3
                if node.executable:
                    perm = 0o755
                elif node.permissions:
                    perm = int(node.permissions, 8)
                else:
                    perm = 0o644
                zinfo.external_attr = (stat.S_IFREG | perm) << 16
                content = node.content or ""
                if node.template_type == "jinja2":
                    try:
                        import jinja2

                        template_obj = jinja2.Template(content)
                        content = template_obj.render(
                            **eval_ctx, **eval_ctx.get("variables", {})
                        )
                    except (ImportError, jinja2.TemplateError, TypeError, ValueError):
                        content = interpolate_text(content, eval_ctx)
                elif node.template_type in ("mustache", "raw"):
                    content = interpolate_text(content, eval_ctx)
                zf.writestr(zinfo, content.encode("utf-8"))

            elif node.type == "symlink":
                zinfo = zipfile.ZipInfo(rel_path)
                zinfo.create_system = 3
                zinfo.external_attr = (stat.S_IFLNK | 0o777) << 16
                zf.writestr(zinfo, (node.target or "").encode("utf-8"))

    @classmethod
    def verify_zip_stream(cls, archive_data: bytes | io.BytesIO) -> dict[str, Any]:
        """Perform streaming decompression verification asserting zero archive corruption."""
        stream = (
            io.BytesIO(archive_data)
            if isinstance(archive_data, (bytes, bytearray))
            else archive_data
        )
        stream.seek(0)

        try:
            with zipfile.ZipFile(stream, "r") as zf:
                bad_file = zf.testzip()
                if bad_file is not None:
                    raise ValueError(
                        f"Archive corruption detected: CRC mismatch or error in {bad_file!r}"
                    )

                files_count = 0
                dirs_count = 0
                total_bytes = 0

                for info in zf.infolist():
                    if info.is_dir():
                        dirs_count += 1
                    else:
                        files_count += 1
                        # Streaming decompression read chunk-by-chunk to verify integrity
                        with zf.open(info, "r") as entry_file:
                            while chunk := entry_file.read(65536):
                                total_bytes += len(chunk)

                return {
                    "valid": True,
                    "files_count": files_count,
                    "dirs_count": dirs_count,
                    "total_bytes": total_bytes,
                }
        except (zipfile.BadZipFile, NotImplementedError, OSError, Exception) as err:
            if isinstance(err, ValueError):
                raise
            raise ValueError(f"Archive corruption detected: {err}") from err

    @classmethod
    def unpack_zip(
        cls, archive_data: bytes | io.BytesIO, dest_dir: str | Path
    ) -> list[Path]:
        """Safely unpack zip archive with strict Zip Slip path traversal confinement."""
        dest_path = Path(dest_dir).resolve()
        dest_path.mkdir(parents=True, exist_ok=True)
        stream = (
            io.BytesIO(archive_data)
            if isinstance(archive_data, (bytes, bytearray))
            else archive_data
        )
        stream.seek(0)
        extracted: list[Path] = []
        dest_prefix = str(dest_path) + os.sep
        with zipfile.ZipFile(stream, "r") as zf:
            for member in zf.infolist():
                target = (dest_path / member.filename).resolve()
                if not (
                    str(target) == str(dest_path)
                    or str(target).startswith(dest_prefix)
                    or target.is_relative_to(dest_path)
                ):
                    raise ValueError("Zip Slip directory traversal detected")
                zf.extract(member, dest_path)
                extracted.append(target)
        return extracted

    extract_zip = unpack_zip


pack_zip = ZipPackager.generate_zip
generate_zip = ZipPackager.generate_zip
generate_bundle = ZipPackager.generate_bundle
verify_zip_stream = ZipPackager.verify_zip_stream
verify_zip_archive = ZipPackager.verify_zip_stream
unpack_zip = ZipPackager.unpack_zip
extract_zip = ZipPackager.unpack_zip
