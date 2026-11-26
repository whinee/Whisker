from __future__ import annotations

import hmac
import logging
import re
import threading
import uuid
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

import httpx
import yaml
from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    FastAPI,
    Header,
    HTTPException,
    Request,
)
from pydantic import BaseModel, Field

from .chunking import split_frontmatter
from .indexer import MarkdownIndexer
from .policy import IndexPolicy, PurposeScopeACL, ScopeAccessDeniedError
from .providers import EmbeddingProvider
from .qdrant_store import COLLECTIONS, VectorStore
from .retrieval import hybrid_search, reciprocal_rank_fusion
from .settings import Settings
from .storage import LexicalStore, purge_tombstone

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger("whiskerledger")


class SearchRequest(BaseModel):
    query: str = Field(min_length=2, max_length=4000)
    corpora: list[Literal["memory", "jdex"]] = Field(
        default_factory=lambda: ["memory", "jdex"], max_length=2
    )
    limit: int = Field(default=6, ge=1, le=20)
    purpose: str = Field(
        default="software_development", description="RA 10173 retrieval purpose tag"
    )


class TombstonePurgeRequest(BaseModel):
    corpus: Literal["memory", "jdex"] = "memory"
    source_path: str
    content: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    consented_research: bool = False
    actor: str = "whiskerledger_dpo"
    reason: str = "status: tombstone"


class ProposalRequest(BaseModel):
    title: str = Field(min_length=3, max_length=160)
    content: str = Field(min_length=10, max_length=30000)
    tags: list[str] = Field(default_factory=list, max_length=20)
    source: str | None = Field(default=None, max_length=500)


class IndexRequest(BaseModel):
    corpora: list[Literal["memory", "jdex"]] = Field(
        default_factory=lambda: ["memory", "jdex"], min_length=1, max_length=2
    )


class Services:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        settings.data_dir.mkdir(parents=True, exist_ok=True)
        self.embeddings = EmbeddingProvider(settings)
        self.vectors = VectorStore(settings)
        self.lexical = LexicalStore(settings.data_dir / "memory-index.sqlite3")
        self.indexer = MarkdownIndexer(
            settings, self.embeddings, self.vectors, self.lexical
        )


settings: Settings | None = None
services: Services | None = None

_jobs: dict[str, dict[str, Any]] = {}
_jobs_lock = threading.Lock()


def get_services(request: Request) -> Services:
    svc = getattr(request.app.state, "services", None)
    if svc is not None:
        return svc
    if services is not None:
        return services
    return request.app.state.services


def require_api_key(
    services: Services = Depends(get_services),
    authorization: str | None = Header(default=None),
) -> None:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Missing bearer token")
    supplied = authorization.removeprefix("Bearer ").strip()
    if not hmac.compare_digest(supplied, services.settings.memory_api_key):
        raise HTTPException(status_code=401, detail="Invalid bearer token")


def _safe_document_path(settings: Settings, corpus: str, relative_path: str) -> Path:
    if corpus not in {"jdex", "memory"}:
        raise HTTPException(status_code=400, detail="Unsupported corpus")
    root = (settings.jdex_root if corpus == "jdex" else settings.memory_root).resolve()
    try:
        candidate = (root / relative_path).resolve(strict=True)
    except (FileNotFoundError, OSError) as exc:
        raise HTTPException(
            status_code=404, detail="Markdown document not found"
        ) from exc
    try:
        candidate.relative_to(root)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Path escapes corpus root") from exc
    if not candidate.is_file() or candidate.suffix.casefold() not in {
        ".md",
        ".markdown",
    }:
        raise HTTPException(status_code=404, detail="Markdown document not found")
    if candidate.stat().st_size > settings.max_file_bytes:
        raise HTTPException(status_code=413, detail="Document exceeds read limit")
    return candidate


_rrf_merge = reciprocal_rank_fusion


def _run_index_job(services: Services, job_id: str, corpora: list[str]) -> None:
    with _jobs_lock:
        _jobs[job_id].update(
            {"status": "running", "started_at": datetime.now(UTC).isoformat()}
        )
    results: dict[str, Any] = {}
    try:
        for corpus in corpora:

            def update_progress(progress: dict[str, Any]) -> None:
                with _jobs_lock:
                    _jobs[job_id]["progress"] = progress

            results[corpus] = services.indexer.index_corpus(
                corpus, progress=update_progress
            )
        with _jobs_lock:
            _jobs[job_id].update(
                {
                    "status": "completed",
                    "results": results,
                    "finished_at": datetime.now(UTC).isoformat(),
                }
            )
    except Exception as exc:
        logger.exception("Index job %s failed", job_id)
        with _jobs_lock:
            _jobs[job_id].update(
                {
                    "status": "failed",
                    "error": str(exc),
                    "finished_at": datetime.now(UTC).isoformat(),
                }
            )


router = APIRouter()


@router.get("/healthz")
def healthz() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/readyz")
def readyz(services: Services = Depends(get_services)) -> dict[str, Any]:
    try:
        qdrant_ok = services.vectors.ready()
        tei_ok = services.embeddings.health()
    except Exception as exc:
        raise HTTPException(
            status_code=503, detail=f"Dependency not ready: {exc}"
        ) from exc
    if not qdrant_ok or not tei_ok:
        raise HTTPException(
            status_code=503, detail={"qdrant": qdrant_ok, "tei": tei_ok}
        )
    return {"status": "ready", "qdrant": qdrant_ok, "tei": tei_ok}


@router.get("/v1/stats", dependencies=[Depends(require_api_key)])
def stats(services: Services = Depends(get_services)) -> dict[str, Any]:
    vector_counts = {
        corpus: services.vectors.count(collection)
        for corpus, collection in COLLECTIONS.items()
    }
    return {
        "collections": COLLECTIONS,
        "vectors": vector_counts,
        "local_index": services.lexical.stats(),
        "embedding_model": services.settings.embedding_model,
        "embedding_dimensions": services.settings.embedding_dimensions,
    }


@router.post("/v1/search", dependencies=[Depends(require_api_key)])
def search(
    request: SearchRequest,
    services: Services = Depends(get_services),
) -> dict[str, Any]:
    corpora = list(dict.fromkeys(request.corpora))
    if not corpora:
        raise HTTPException(status_code=400, detail="At least one corpus is required")

    try:
        PurposeScopeACL.check_query_intent(request.purpose, request.query)
    except ScopeAccessDeniedError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc

    try:
        results = hybrid_search(
            request.query,
            corpora=corpora,
            vectors=services.vectors,
            lexical=services.lexical,
            embeddings=services.embeddings,
            limit=request.limit,
            k=60,
        )
    except (httpx.HTTPError, KeyError, RuntimeError) as exc:
        logger.exception("Retrieval failed")
        raise HTTPException(
            status_code=503, detail=f"Retrieval dependency failed: {exc}"
        ) from exc

    filtered_results = []
    for item in results:
        source_path = item.get("source_path", "")
        tags = item.get("tags", [])
        title = item.get("title", "")
        try:
            PurposeScopeACL.check_scope_access(
                request.purpose, source_path, tags=tags, title=title
            )
        except ScopeAccessDeniedError as exc:
            raise HTTPException(
                status_code=403,
                detail=f"Unauthorized scope query: routine/coding query cannot retrieve protected records: {exc}",
            ) from exc
        filtered_results.append(item)

    return {
        "query": request.query,
        "results": [
            {
                "corpus": item.get("corpus"),
                "source_path": item.get("source_path"),
                "title": item.get("title"),
                "heading": item.get("heading", ""),
                "snippet": item.get("text", ""),
                "tags": item.get("tags", []),
                "score": item.get("fusion_score", 0.0),
                "retrieval_methods": item.get("retrieval_methods", []),
                "updated_at": item.get("updated_at"),
            }
            for item in filtered_results
        ],
    }


@router.post("/v1/documents/read", dependencies=[Depends(require_api_key)])
def read_document(
    payload: dict[str, str],
    services: Services = Depends(get_services),
) -> dict[str, Any]:
    corpus = payload.get("corpus", "jdex")
    relative_path = payload.get("path", "")
    purpose = payload.get("purpose", "software_development")
    if not relative_path:
        raise HTTPException(status_code=400, detail="path is required")
    path = _safe_document_path(services.settings, corpus, relative_path)
    root = (
        services.settings.jdex_root
        if corpus == "jdex"
        else services.settings.memory_root
    ).resolve()
    canonical_relative = path.relative_to(root).as_posix()
    content = path.read_text(encoding="utf-8", errors="replace")
    metadata, body = split_frontmatter(content)
    try:
        PurposeScopeACL.check_scope_access(
            purpose,
            canonical_relative,
            tags=metadata.get("tags", []),
            title=metadata.get("title", ""),
        )
    except ScopeAccessDeniedError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc

    policy = IndexPolicy(services.settings.index_policy_file)
    if policy.excluded(corpus, canonical_relative, metadata):
        raise HTTPException(
            status_code=403,
            detail="Document is excluded by the indexing/privacy policy",
        )
    return {
        "corpus": corpus,
        "path": canonical_relative,
        "metadata": metadata,
        "content": body,
    }


@router.post("/v1/purge/tombstone", dependencies=[Depends(require_api_key)])
def purge_tombstone_endpoint(
    request: TombstonePurgeRequest,
    services: Services = Depends(get_services),
) -> dict[str, Any]:
    collection = COLLECTIONS.get(request.corpus, "personal_memory")
    removed_point_ids = purge_tombstone(
        vectors=services.vectors,
        lexical=services.lexical,
        collection=collection,
        corpus=request.corpus,
        source_path=request.source_path,
        reason=request.reason,
        actor=request.actor,
        content=request.content,
        metadata=request.metadata,
        consented_research=request.consented_research,
    )
    return {
        "status": "purged",
        "statutory_basis": "RA 10173 Section 16 Right to Erasure",
        "corpus": request.corpus,
        "source_path": request.source_path,
        "purged_points": removed_point_ids,
        "consented_research_retained": request.consented_research,
    }


@router.post("/v1/admin/index", dependencies=[Depends(require_api_key)])
def start_index(
    request: IndexRequest,
    background_tasks: BackgroundTasks,
    services: Services = Depends(get_services),
) -> dict[str, Any]:
    job_id = uuid.uuid4().hex
    with _jobs_lock:
        _jobs[job_id] = {"id": job_id, "status": "queued", "corpora": request.corpora}
    background_tasks.add_task(_run_index_job, services, job_id, request.corpora)
    return {"job_id": job_id, "status": "queued", "corpora": request.corpora}


@router.get("/v1/admin/index/{job_id}", dependencies=[Depends(require_api_key)])
def index_status(job_id: str) -> dict[str, Any]:
    with _jobs_lock:
        job = _jobs.get(job_id)
        if not job:
            raise HTTPException(status_code=404, detail="Index job not found")
        return dict(job)


def _slugify(value: str) -> str:
    value = value.casefold().strip()
    value = re.sub(r"[^a-z0-9]+", "-", value)
    return value.strip("-")[:72] or "memory-proposal"


@router.post("/v1/memory/proposals", dependencies=[Depends(require_api_key)])
def create_memory_proposal(
    request: ProposalRequest,
    services: Services = Depends(get_services),
) -> dict[str, Any]:
    memory_root = services.settings.memory_root.resolve()
    inbox = memory_root / "inbox"
    inbox.mkdir(parents=True, exist_ok=True)
    try:
        inbox.resolve(strict=True).relative_to(memory_root)
    except ValueError as exc:
        raise HTTPException(
            status_code=400, detail="Memory inbox escapes the writable memory root"
        ) from exc
    now = datetime.now(UTC)
    filename = f"{now:%Y-%m-%d}-{_slugify(request.title)}.md"
    path = inbox / filename
    counter = 2
    while path.exists():
        path = inbox / f"{now:%Y-%m-%d}-{_slugify(request.title)}-{counter}.md"
        counter += 1

    try:
        path.resolve().relative_to(memory_root)
    except ValueError as exc:
        raise HTTPException(
            status_code=400, detail="Proposal path escapes memory root"
        ) from exc

    frontmatter = {
        "id": f"memory.proposal.{uuid.uuid4().hex[:12]}",
        "type": "proposed-memory",
        "status": "needs-review",
        "created_at": now.isoformat(),
        "tags": request.tags,
    }
    if request.source:
        frontmatter["source"] = request.source
    document = f"---\n{yaml.safe_dump(frontmatter, sort_keys=False, allow_unicode=True)}---\n\n# {request.title}\n\n{request.content.strip()}\n"
    try:
        with path.open("x", encoding="utf-8") as handle:
            handle.write(document)
    except OSError as exc:
        logger.exception("Could not create memory proposal")
        raise HTTPException(
            status_code=500, detail="Could not write memory proposal"
        ) from exc

    return {
        "status": "created",
        "path": path.relative_to(memory_root).as_posix(),
        "filename": path.name,
        "review_status": "needs-review",
        "index_status": "pending",
    }


def create_app(app_settings: Settings | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        global services
        resolved_services = services
        if resolved_services is None:
            resolved_settings = app_settings or settings or Settings.from_env()
            resolved_services = Services(resolved_settings)
        app.state.services = resolved_services
        yield

    app = FastAPI(
        title="WhiskerLedger Memory API",
        version="0.1.0",
        description="Markdown-first memory and JDex retrieval. Markdown remains canonical.",
        lifespan=lifespan,
    )
    app.include_router(router)
    return app


app = create_app()
