"""Whisker? I barely know 'er!"""

from . import finance, foldher, life, music
from .clinical import (
    ClinicalDatabase,
    ClinicalService,
    PsychiatristPacketGenerator,
)
from .config_pipeline import (
    deep_merge,
    ingest_directory,
    load_semantic_yaml,
    merge_semantic_configs,
)
from .core import (
    BubbledQuery,
    ChatMessage,
    ChatSession,
    Database,
    KanbanCard,
    MemoryProposal,
    TaskNode,
    create_app,
)
from .privacy import BidirectionalRedactor

__version__ = "0.1.0"
__all__ = [
    "BidirectionalRedactor",
    "BubbledQuery",
    "ChatMessage",
    "ChatSession",
    "ClinicalDatabase",
    "ClinicalService",
    "Database",
    "KanbanCard",
    "MemoryProposal",
    "PsychiatristPacketGenerator",
    "TaskNode",
    "create_app",
    "deep_merge",
    "finance",
    "foldher",
    "ide",
    "ingest_directory",
    "life",
    "load_semantic_yaml",
    "merge_semantic_configs",
    "music",
]
