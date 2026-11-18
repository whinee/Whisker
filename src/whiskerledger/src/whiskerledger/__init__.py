"""WhiskerLedger Markdown-first memory service."""

from __future__ import annotations

import sys

from . import (
    chunking,
    indexer,
    main,
    policy,
    providers,
    qdrant_store,
    retrieval,
    settings,
    storage,
)
from .main import create_app
from .retrieval import hybrid_search, reciprocal_rank_fusion
from .settings import Settings

__version__ = "0.1.0"

__all__ = [
    "Settings",
    "__version__",
    "create_app",
    "hybrid_search",
    "reciprocal_rank_fusion",
]

# Aliases for transition compatibility
sys.modules.setdefault("memory_api", sys.modules[__name__])
sys.modules.setdefault("memory_api.chunking", chunking)
sys.modules.setdefault("memory_api.indexer", indexer)
sys.modules.setdefault("memory_api.main", main)
sys.modules.setdefault("memory_api.policy", policy)
sys.modules.setdefault("memory_api.providers", providers)
sys.modules.setdefault("memory_api.qdrant_store", qdrant_store)
sys.modules.setdefault("memory_api.retrieval", retrieval)
sys.modules.setdefault("memory_api.settings", settings)
sys.modules.setdefault("memory_api.storage", storage)
