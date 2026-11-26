from __future__ import annotations

import os
import sys
import tempfile
from collections.abc import Generator
from pathlib import Path

# Add tests directory to sys.path
sys.path.insert(0, str(Path(__file__).resolve().parent))

# Provide safe fallback environment variables for test collection
_TEST_TEMP_BASE = tempfile.mkdtemp(prefix="whiskerledger_test_base_")
_DEFAULT_KEY = "test-secret-key-at-least-32-chars-long-12345"  # gitleaks:allow
os.environ.setdefault("MEMORY_API_KEY", _DEFAULT_KEY)
os.environ.setdefault("JDEX_ROOT", str(Path(_TEST_TEMP_BASE) / "jdex"))
os.environ.setdefault("MEMORY_ROOT", str(Path(_TEST_TEMP_BASE) / "memory"))
os.environ.setdefault("MEMORY_DATA_DIR", str(Path(_TEST_TEMP_BASE) / "data"))
_REPO_POLICY = Path(__file__).resolve().parent.parent / "config" / "index-policy.yaml"
os.environ.setdefault("INDEX_POLICY_FILE", str(_REPO_POLICY))

import pytest
from fakes import FakeEmbeddingProvider
from fastapi.testclient import TestClient
from qdrant_client import QdrantClient

from whiskerledger.indexer import MarkdownIndexer
from whiskerledger.main import Services, create_app, get_services
from whiskerledger.qdrant_store import VectorStore
from whiskerledger.settings import Settings
from whiskerledger.storage import LexicalStore


@pytest.fixture
def fake_settings(tmp_path: Path) -> Settings:
    """Hermetic settings rooted entirely in tmp_path."""
    jdex_root = tmp_path / "jdex"
    memory_root = tmp_path / "memory"
    data_dir = tmp_path / "data"
    policy_file = tmp_path / "index-policy.yaml"

    jdex_root.mkdir(parents=True, exist_ok=True)
    memory_root.mkdir(parents=True, exist_ok=True)
    data_dir.mkdir(parents=True, exist_ok=True)

    if _REPO_POLICY.exists():
        policy_file.write_bytes(_REPO_POLICY.read_bytes())
    else:
        policy_file.write_text(
            "jdex:\n  exclude_prefixes: ['10-19 Life Admin']\n"
            "  exclude_path_terms: ['secret', 'credential']\n"
            "  exclude_directory_names: ['.git', 'node_modules']\n"
            "memory:\n  exclude_prefixes: ['templates']\n"
            "  exclude_path_terms: []\n  exclude_directory_names: ['.git']\n",
            encoding="utf-8",
        )

    return Settings(
        jdex_root=jdex_root,
        memory_root=memory_root,
        data_dir=data_dir,
        tei_base_url="http://fake-tei:80",
        qdrant_url="http://fake-qdrant:6333",
        embedding_model="test-embedding-model-v1",
        embedding_dimensions=4,
        memory_api_key="test-secret-key-at-least-32-chars-long-12345",  # gitleaks:allow
        index_policy_file=policy_file,
        chunk_max_chars=1100,
        chunk_overlap_chars=160,
        max_file_bytes=2 * 1024 * 1024,
        default_search_limit=6,
    )


@pytest.fixture
def fake_embeddings(fake_settings: Settings) -> FakeEmbeddingProvider:
    return FakeEmbeddingProvider(fake_settings)


@pytest.fixture
def fake_vectors(fake_settings: Settings) -> VectorStore:
    store = VectorStore(fake_settings)
    store.client = QdrantClient(":memory:")
    return store


@pytest.fixture
def fake_lexical(fake_settings: Settings) -> LexicalStore:
    return LexicalStore(fake_settings.data_dir / "test-index.sqlite3")


@pytest.fixture
def test_services(
    fake_settings: Settings,
    fake_embeddings: FakeEmbeddingProvider,
    fake_vectors: VectorStore,
    fake_lexical: LexicalStore,
) -> Services:
    services = Services.__new__(Services)
    services.settings = fake_settings
    services.embeddings = fake_embeddings
    services.vectors = fake_vectors
    services.lexical = fake_lexical
    services.indexer = MarkdownIndexer(
        fake_settings, fake_embeddings, fake_vectors, fake_lexical
    )
    return services


@pytest.fixture
def client(test_services: Services) -> Generator[TestClient, None, None]:
    test_app = create_app(test_services.settings)
    test_app.dependency_overrides[get_services] = lambda: test_services
    test_app.state.services = test_services
    with TestClient(test_app, raise_server_exceptions=False) as c:
        yield c


@pytest.fixture
def auth_header(fake_settings: Settings) -> dict[str, str]:
    return {"Authorization": f"Bearer {fake_settings.memory_api_key}"}
