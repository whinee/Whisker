"""Technical interview Q&A flashcards generator for detected job technology stacks."""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass


@dataclass
class InterviewFlashcard:
    """CAR-009: Technical interview question and answer flashcard."""

    tech: str
    category: str
    question: str
    answer: str
    difficulty: str  # "junior", "mid", "senior"


TECH_FLASHCARD_KNOWLEDGE_BASE: dict[str, list[dict[str, str]]] = {
    "python": [
        {
            "category": "Concurrency & Internals",
            "question": "How does Python asyncio differ from threading, and when should each be used?",
            "answer": "Asyncio uses cooperative multitasking with a single-threaded event loop, ideal for I/O-bound tasks with many idle waits. Threading uses OS-level preemption subject to the Global Interpreter Lock (GIL), suitable for I/O where libraries release GIL, but multiprocessing is required for CPU-bound tasks.",
            "difficulty": "mid",
        },
        {
            "category": "Memory & Execution",
            "question": "What is the difference between a generator and a standard iterator in Python?",
            "answer": "A generator is a function using the 'yield' keyword that produces items lazily on demand without storing the full collection in memory. An iterator is any object implementing __iter__() and __next__(). Generators provide memory-efficient stream processing with simpler syntax.",
            "difficulty": "junior",
        },
        {
            "category": "Language Semantics",
            "question": "Explain how Python decorators work and how functools.wraps preserves metadata.",
            "answer": "A decorator is a higher-order function that takes another function, extends or wraps its execution, and returns a callable. functools.wraps copies the original function's __name__, __doc__, and __annotations__ to the wrapper, preventing introspection breakdown.",
            "difficulty": "mid",
        },
    ],
    "fastapi": [
        {
            "category": "Architecture & Dependency Injection",
            "question": "How does FastAPI's Depends() mechanism resolve dependencies, and how can it be overridden in tests?",
            "answer": "Depends() builds a dependency graph resolved per request, supporting caching across sub-dependencies. In tests, app.dependency_overrides[dep_func] = mock_dep swaps dependencies without monkeypatching.",
            "difficulty": "mid",
        },
        {
            "category": "Data Validation",
            "question": "How does Pydantic v2 integrate into FastAPI for request serialization and validation?",
            "answer": "Pydantic v2 uses a Rust-based core (pydantic-core) for schema validation against type hints, automatically rejecting malformed JSON with 422 Unprocessable Entity responses and generating OpenAPI schemas.",
            "difficulty": "junior",
        },
    ],
    "linux": [
        {
            "category": "System Administration & Signals",
            "question": "What is the difference between SIGTERM (15) and SIGKILL (9) in Linux process management?",
            "answer": "SIGTERM requests graceful termination and can be caught or handled by the process to clean up resources, sockets, and temp files. SIGKILL cannot be caught or ignored; the Linux kernel immediately terminates the process and releases its memory pages.",
            "difficulty": "junior",
        },
        {
            "category": "Filesystems & I/O",
            "question": "What happens to open file descriptors when an unlinked file is still held open by a process?",
            "answer": "The directory entry is removed immediately, but the inode and data blocks remain allocated on disk until the last holding process closes its file descriptor or exits. Disk space is reclaimed only upon descriptor closure.",
            "difficulty": "mid",
        },
    ],
    "postgresql": [
        {
            "category": "Database Engineering & Indexing",
            "question": "When would you choose a GIN index over a standard B-tree index in PostgreSQL?",
            "answer": "B-tree indexes are optimized for scalar equality and range queries (<, <=, =, >=, >). GIN (Generalized Inverted Index) is designed for composite elements like JSONB, arrays, and full-text search, mapping elements to row pointers.",
            "difficulty": "senior",
        },
        {
            "category": "Transactions & Isolation",
            "question": "What is MVCC (Multi-Version Concurrency Control) in PostgreSQL, and how does VACUUM relate to it?",
            "answer": "MVCC creates new tuple versions on UPDATE/DELETE rather than locking rows in place, allowing readers to never block writers and writers to never block readers. VACUUM reclaims dead tuples once transactions that could see them finish.",
            "difficulty": "mid",
        },
    ],
    "docker": [
        {
            "category": "Containerization & Security",
            "question": "Why are multi-stage Docker builds critical for production container security and size?",
            "answer": "Multi-stage builds separate build-time dependencies (compilers, build caches, dev headers) from runtime artifacts. Only the minimal runtime binary and required libraries are copied to the final lean image, minimizing attack surface and disk footprint.",
            "difficulty": "junior",
        },
        {
            "category": "Kernel Primitives",
            "question": "What Linux kernel primitives isolate Docker containers from the host OS?",
            "answer": "Namespaces provide workspace isolation (PID, NET, IPC, MNT, UTS, USER), cgroups enforce resource limits (CPU, memory, I/O), and seccomp/AppArmor restrict allowed system calls.",
            "difficulty": "senior",
        },
    ],
    "git": [
        {
            "category": "Version Control",
            "question": "What is the practical difference between 'git merge' and 'git rebase'?",
            "answer": "Merge preserves commit history exactly as it occurred with a merge commit, maintaining true branches. Rebase rewrites commit history by replaying topic commits on top of the target base, creating a linear history.",
            "difficulty": "junior",
        },
    ],
    "bash": [
        {
            "category": "Shell Scripting & Safety",
            "question": "Why is 'set -euo pipefail' standard in robust production Bash scripts?",
            "answer": "'-e' exits immediately if any command fails, '-u' treats unset variables as errors, and '-o pipefail' ensures a pipeline returns the exit code of the last failing command rather than masking failures with a succeeding tail command.",
            "difficulty": "junior",
        },
    ],
}


class InterviewPrepGenerator:
    """
    CAR-009: Generates technical interview Q&A flashcards for detected job technology stacks.
    """

    def __init__(
        self, knowledge_base: dict[str, list[dict[str, str]]] | None = None
    ) -> None:
        self.kb = knowledge_base or TECH_FLASHCARD_KNOWLEDGE_BASE

    def detect_technologies(self, requirements_or_text: str | list[str]) -> list[str]:
        """Detect known tech stack items from text or list of requirement strings."""
        if isinstance(requirements_or_text, list):
            joined = " ".join(requirements_or_text).lower()
        else:
            joined = requirements_or_text.lower()

        detected: list[str] = []
        for tech in self.kb:
            if re.search(r"\b" + re.escape(tech) + r"\b", joined):
                detected.append(tech)

        if not detected:
            detected = ["python", "linux"]
        return detected

    def generate_flashcards(
        self,
        tech_stack: str | list[str],
        max_per_tech: int = 3,
    ) -> list[InterviewFlashcard]:
        """Generate targeted interview flashcards for the detected technology stack."""
        if isinstance(tech_stack, str):
            detected_techs = self.detect_technologies(tech_stack)
        else:
            detected_techs = [t.lower().strip() for t in tech_stack]

        cards: list[InterviewFlashcard] = []
        for tech in detected_techs:
            entries = self.kb.get(tech)
            if entries:
                for entry in entries[:max_per_tech]:
                    cards.append(
                        InterviewFlashcard(
                            tech=tech.title() if len(tech) > 3 else tech.upper(),
                            category=entry["category"],
                            question=entry["question"],
                            answer=entry["answer"],
                            difficulty=entry["difficulty"],
                        )
                    )
            else:
                cards.append(
                    InterviewFlashcard(
                        tech=tech.title(),
                        category="System Architecture",
                        question=f"What are key architectural trade-offs when implementing {tech} in high-reliability distributed systems?",
                        answer=f"Evaluate latency, memory footprint, recovery mechanisms, data consistency guarantees, and observability when integrating {tech}.",
                        difficulty="mid",
                    )
                )

        return cards

    def export_flashcards_markdown(
        self,
        flashcards: list[InterviewFlashcard],
        title: str = "### Technical Interview Q&A Flashcards",
    ) -> str:
        """Format flashcards as clean Markdown with zero em dashes."""
        lines: list[str] = [title, ""]
        if not flashcards:
            lines.append("*(Zero flashcards generated)*")
            return "\n".join(lines)

        for idx, card in enumerate(flashcards, start=1):
            lines.append(
                f"#### {idx}. [{card.tech}] {card.category} ({card.difficulty.title()})"
            )
            lines.append(f"**Q:** {card.question}")
            lines.append("")
            lines.append(f"**A:** {card.answer}")
            lines.append("")

        return "\n".join(lines)

    def export_flashcards_json(self, flashcards: list[InterviewFlashcard]) -> str:
        """Serialize flashcards list to JSON."""
        return json.dumps([asdict(c) for c in flashcards], indent=2)
