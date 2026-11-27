"""00.05 AI/11 voice-inbox Faster-Whisper pipeline: Audio ingestion, glossary normalization, and memory proposal generation."""

from __future__ import annotations

import re
import shutil
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

try:
    from whisker.core.models import KanbanCard
except ImportError:
    from src.core.models import KanbanCard

try:
    from faster_whisper import WhisperModel

    FASTER_WHISPER_AVAILABLE = True
except ImportError:
    WhisperModel = None
    FASTER_WHISPER_AVAILABLE = False

SUPPORTED_AUDIO_EXTENSIONS: tuple[str, ...] = (
    ".wav",
    ".mp3",
    ".m4a",
    ".ogg",
    ".flac",
    ".opus",
)

DEFAULT_GLOSSARY: dict[str, str] = {
    r"\bwhin\s*yaan\b": "whinyaan",
    r"\bwin\s*yaan\b": "whinyaan",
    r"\blyra\s*plasma\b": "Lyra Phasma",
    r"\blyra\s*fasma\b": "Lyra Phasma",
    r"\bsezanne\b": "Cezanne",
    r"\bsays\s*anne\b": "Cezanne",
    r"\bnet\s*bird\b": "NetBird",
    r"\bcomodo\b": "Komodo",
    r"\bprox\s*mox\b": "Proxmox",
    r"\bprocks\s*mox\b": "Proxmox",
    r"\bcv\s*su\b": "CvSU",
    r"\bc\s*v\s*s\s*u\b": "CvSU",
    r"\bopen\s*media\s*vault\b": "OMV",
    r"\bwhisker\s*frame\b": "WhiskerFrame",
    r"\bwhisker\s*deck\b": "WhiskerFrame",
    r"\bpebble\s*recall\b": "Pebble Recall",
    r"\bklik\s*a\s*snap\b": "Klik-A-Snap",
    r"\braizen\b": "Raizen Systems",
}

FILLER_WORDS_PATTERN = re.compile(
    r"\b(um|uh|er|ah|you know|basically|actually)\b",
    re.IGNORECASE,
)


@dataclass
class PersonalGlossary:
    """Glossary and phonetic normalizer for cleaning voice transcriptions."""

    mappings: dict[str, str] = field(default_factory=lambda: dict(DEFAULT_GLOSSARY))

    def clean(self, raw_text: str) -> str:
        """Strip conversational filler words and apply domain vocabulary corrections."""
        cleaned = FILLER_WORDS_PATTERN.sub("", raw_text)
        for pattern, replacement in self.mappings.items():
            cleaned = re.sub(pattern, replacement, cleaned, flags=re.IGNORECASE)

        cleaned = re.sub(r"[ \t]+", " ", cleaned)
        cleaned = re.sub(r"([.!?])\s*", r"\1 ", cleaned).strip()
        return cleaned


@dataclass
class TranscriptionResult:
    """Result of audio speech-to-text processing."""

    text: str
    language: str = "en"
    duration: float = 0.0


class FasterWhisperTranscriber:
    """Wrapper around faster-whisper WhisperModel with dynamic loading and test fallback."""

    def __init__(
        self,
        model_size: str = "base",
        device: str = "cpu",
        compute_type: str = "int8",
        transcribe_fn: Callable[[Path], TranscriptionResult] | None = None,
    ) -> None:
        self.model_size = model_size
        self.device = device
        self.compute_type = compute_type
        self.transcribe_fn = transcribe_fn
        self._model: Any = None

    def _load_model(self) -> Any:
        if self._model is None:
            if not FASTER_WHISPER_AVAILABLE or WhisperModel is None:
                raise RuntimeError(
                    "faster-whisper is not installed. Install with 'uv pip install faster-whisper'"
                )
            self._model = WhisperModel(
                self.model_size,
                device=self.device,
                compute_type=self.compute_type,
            )
        return self._model

    def transcribe(self, audio_path: Path) -> TranscriptionResult:
        """Transcribe an audio file into text."""
        if self.transcribe_fn is not None:
            return self.transcribe_fn(audio_path)

        if not FASTER_WHISPER_AVAILABLE or WhisperModel is None:
            raise RuntimeError(
                "faster-whisper is not installed. Install with 'uv pip install faster-whisper'"
            )

        model = self._load_model()
        segments, info = model.transcribe(str(audio_path), beam_size=5)
        text = " ".join(seg.text for seg in segments).strip()
        return TranscriptionResult(
            text=text,
            language=getattr(info, "language", "en"),
            duration=getattr(info, "duration", 0.0),
        )


def transcribe_audio(
    audio_path: Path | str,
    model_size: str = "base",
    device: str = "cpu",
    compute_type: str = "int8",
    fallback_transcription: str | None = None,
) -> TranscriptionResult:
    """Convenience function to transcribe audio using faster-whisper with graceful degradation."""
    if not FASTER_WHISPER_AVAILABLE or WhisperModel is None:
        if fallback_transcription is not None:
            return TranscriptionResult(
                text=fallback_transcription,
                language="en",
                duration=0.0,
            )
        raise RuntimeError(
            "faster-whisper is not installed. Install with 'uv pip install faster-whisper'"
        )

    transcriber = FasterWhisperTranscriber(
        model_size=model_size,
        device=device,
        compute_type=compute_type,
    )
    return transcriber.transcribe(Path(audio_path))


@dataclass
class VoiceMemoProposal:
    """Structured proposal generated from an audio thought memo."""

    id: str
    title: str
    date: datetime
    source_audio: str
    cleaned_text: str
    raw_transcript: str
    proposal_file_path: Path | None = None
    whiskerwork_card: dict[str, Any] = field(default_factory=dict)

    def to_kanban_card(self) -> KanbanCard:
        """Build a pinned Ideas Bin Kanban card. Voice memos land in the backlog column."""
        return KanbanCard(
            title=self.title,
            description=f"Voice memo from {self.source_audio}. Proposal: {self.proposal_file_path}",
            status="backlog",
            category="ideas_bin",
            is_pinned=True,
        )


class VoiceInboxProcessor:
    """
    Watches 00.05 AI/11 voice-inbox/ and transforms audio notes into
    structured markdown memory proposals stored in 00.05 AI/12 memory-proposals/.
    """

    def __init__(
        self,
        transcriber: FasterWhisperTranscriber | None = None,
        glossary: PersonalGlossary | None = None,
    ) -> None:
        self.transcriber = transcriber or FasterWhisperTranscriber()
        self.glossary = glossary or PersonalGlossary()

    @staticmethod
    def _generate_title(text: str) -> str:
        """Derive a short, meaningful title from the initial sentence."""
        first_line = text.split("\n")[0].strip()
        first_sentence = re.split(r"[.!?]", first_line)[0].strip()
        if not first_sentence:
            return "Voice Thought"
        words = first_sentence.split()[:7]
        return " ".join(words)

    def process_audio(
        self,
        audio_path: Path | str,
        proposals_dir: Path | str,
        archive_dir: Path | str | None = None,
    ) -> VoiceMemoProposal:
        """
        Transcribe audio, normalize text, write structured note to proposals_dir,
        and optionally archive the source audio file.
        """
        audio_file = Path(audio_path).resolve()
        if not audio_file.exists():
            raise FileNotFoundError(f"Audio file not found: {audio_file}")
        if audio_file.suffix.lower() not in SUPPORTED_AUDIO_EXTENSIONS:
            raise ValueError(
                f"Unsupported audio format '{audio_file.suffix}'. Supported extensions: {SUPPORTED_AUDIO_EXTENSIONS}"
            )

        proposals_path = Path(proposals_dir).resolve()
        proposals_path.mkdir(parents=True, exist_ok=True)

        res = self.transcriber.transcribe(audio_file)
        raw_text = res.text
        cleaned_text = self.glossary.clean(raw_text)

        title = self._generate_title(cleaned_text or raw_text)
        timestamp = datetime.now(UTC)
        slug = re.sub(r"[^\w-]", "-", title.lower()).strip("-")[:40] or "note"
        filename = f"{timestamp.strftime('%Y%m%d_%H%M%S')}_{slug}.md"
        output_file = proposals_path / filename

        markdown_content = (
            f"---\n"
            f'title: "{title}"\n'
            f'date: "{timestamp.isoformat()}"\n'
            f'source_audio: "{audio_file.name}"\n'
            f'status: "pending_review"\n'
            f"tags:\n"
            f'  - "voice-memo"\n'
            f'  - "proposal"\n'
            f"---\n\n"
            f"# {title}\n\n"
            f"## Cleaned Notes\n\n"
            f"{cleaned_text}\n\n"
            f"<details>\n"
            f"<summary>Raw Transcript</summary>\n\n"
            f"{raw_text}\n"
            f"</details>\n"
        )

        output_file.write_text(markdown_content, encoding="utf-8")

        whiskerwork_card = {
            "title": title,
            "category": "ideas_bin",
            "status": "unread",
            "pinned": True,
            "is_pinned": True,
            "source_file": str(output_file),
            "timestamp": timestamp.isoformat(),
        }

        if archive_dir:
            archive_path = Path(archive_dir).resolve()
            if any(
                str(archive_path).startswith(p)
                for p in ("/etc", "/root", "/boot", "/proc", "/sys", "/dev", "/var")
            ):
                raise ValueError(f"Sensitive destination path forbidden: {archive_dir}")
            archive_path.mkdir(parents=True, exist_ok=True)
            shutil.move(str(audio_file), str(archive_path / audio_file.name))

        return VoiceMemoProposal(
            id=slug,
            title=title,
            date=timestamp,
            source_audio=audio_file.name,
            cleaned_text=cleaned_text,
            raw_transcript=raw_text,
            proposal_file_path=output_file,
            whiskerwork_card=whiskerwork_card,
        )

    async def a_process_audio(
        self,
        audio_path: Path | str,
        proposals_dir: Path | str,
        archive_dir: Path | str | None = None,
        db: Any = None,
    ) -> tuple[VoiceMemoProposal, KanbanCard | None]:
        """Process audio file and optionally persist the pinned Ideas Bin card to Kanban database."""
        proposal = self.process_audio(audio_path, proposals_dir, archive_dir)
        card = None
        if db is not None:
            card = await db.create_card(proposal.to_kanban_card())
        return proposal, card

    def scan_inbox(
        self,
        inbox_dir: Path | str,
        proposals_dir: Path | str,
        archive_dir: Path | str | None = None,
    ) -> list[VoiceMemoProposal]:
        """
        Scan inbox_dir for audio recordings and process all pending audio files into proposals.
        """
        inbox_path = Path(inbox_dir).resolve()
        if not inbox_path.exists():
            return []

        proposals: list[VoiceMemoProposal] = []
        for file in sorted(inbox_path.iterdir()):
            if file.is_file() and file.suffix.lower() in SUPPORTED_AUDIO_EXTENSIONS:
                try:
                    proposal = self.process_audio(file, proposals_dir, archive_dir)
                    proposals.append(proposal)
                except Exception:
                    continue

        return proposals

    async def a_scan_inbox(
        self,
        inbox_dir: Path | str,
        proposals_dir: Path | str,
        archive_dir: Path | str | None = None,
        db: Any = None,
    ) -> list[VoiceMemoProposal]:
        """Scan inbox_dir, process recordings into proposals, and persist cards to Kanban database if db is provided."""
        inbox_path = Path(inbox_dir).resolve()
        if not inbox_path.exists():
            return []

        proposals: list[VoiceMemoProposal] = []
        for file in sorted(inbox_path.iterdir()):
            if file.is_file() and file.suffix.lower() in SUPPORTED_AUDIO_EXTENSIONS:
                try:
                    proposal, _ = await self.a_process_audio(
                        file, proposals_dir, archive_dir, db=db
                    )
                    proposals.append(proposal)
                except Exception:
                    continue

        return proposals

    def process_action_draft_to_inbox(
        self,
        audio_path: Path | str,
        p01_inbox_dir: Path | str,
        archive_dir: Path | str | None = None,
    ) -> Path:
        """
        Transcribe voice note with faster-whisper, format into bulleted action drafts,
        and write directly to P01.01 Inbox directory.
        """
        audio_file = Path(audio_path).resolve()
        if not audio_file.exists():
            raise FileNotFoundError(f"Audio file not found: {audio_file}")

        inbox_path = Path(p01_inbox_dir).resolve()
        inbox_path.mkdir(parents=True, exist_ok=True)

        res = self.transcriber.transcribe(audio_file)
        raw_text = res.text
        cleaned_text = self.glossary.clean(raw_text)

        title = self._generate_title(cleaned_text or raw_text)
        timestamp = datetime.now(UTC)
        slug = re.sub(r"[^\w-]", "-", title.lower()).strip("-")[:40] or "action-draft"
        filename = f"{timestamp.strftime('%Y%m%d_%H%M%S')}_{slug}.md"
        out_file = inbox_path / filename

        draft_content = format_action_draft(
            cleaned_text=cleaned_text,
            raw_text=raw_text,
            title=title,
            audio_filename=audio_file.name,
            timestamp=timestamp,
        )
        out_file.write_text(draft_content, encoding="utf-8")

        if archive_dir:
            arch_path = Path(archive_dir).resolve()
            arch_path.mkdir(parents=True, exist_ok=True)
            shutil.move(str(audio_file), str(arch_path / audio_file.name))

        return out_file


def extract_action_items(text: str) -> list[str]:
    """Extract actionable bullet items from transcribed voice notes."""
    items: list[str] = []
    lines = [
        line.strip() for line in re.split(r"(?<=[.!?])\s+|\n+", text) if line.strip()
    ]
    action_keywords = (
        "need to",
        "needs to",
        "must",
        "should",
        "have to",
        "remember to",
        "todo",
        "follow up",
        "check",
        "fix",
        "update",
        "port",
        "implement",
        "build",
        "configure",
        "review",
        "submit",
        "compile",
        "send",
        "write",
    )
    for line in lines:
        lower = line.lower()
        if any(kw in lower for kw in action_keywords) or len(lines) <= 2:
            clean_item = re.sub(
                r"^[-*•]?\s*(please\s+|to\s+)?", "", line, flags=re.IGNORECASE
            ).strip()
            if clean_item and clean_item not in items:
                items.append(clean_item)

    if not items and lines:
        items = [lines[0]]
    return items


def format_action_draft(
    cleaned_text: str,
    raw_text: str = "",
    title: str = "",
    audio_filename: str = "",
    timestamp: datetime | None = None,
    action_items: list[str] | None = None,
    **kwargs: Any,
) -> str:
    """Format transcribed voice notes into bulleted action drafts in P01.01 Inbox."""
    # Handle callers passing (cleaned_text, audio_filename)
    if (
        not audio_filename
        and raw_text
        and (raw_text.endswith(SUPPORTED_AUDIO_EXTENSIONS) or not title)
    ):
        audio_filename = raw_text
        raw_text = cleaned_text

    raw_text_val = raw_text or cleaned_text

    # Derive safe title from first line / sentence
    raw_title = title or VoiceInboxProcessor._generate_title(
        cleaned_text or raw_text_val
    )
    first_title_line = re.split(r"[\r\n]", raw_title)[0].strip()
    clean_title = (
        re.sub(r'["\\]', "'", first_title_line).replace("---", "- - -").strip()
    )
    if not clean_title:
        clean_title = "Voice Thought"

    clean_audio = (
        re.sub(r'["\r\n\\]', "", audio_filename).replace("---", "- - -").strip()
    )
    if not clean_audio:
        clean_audio = "voice_memo.wav"

    ts = timestamp or datetime.now(UTC)
    items = (
        action_items
        if action_items is not None
        else extract_action_items(cleaned_text or raw_text_val)
    )

    bullet_lines = (
        "\n".join(f"- [ ] {item}" for item in items)
        if items
        else "- [ ] Review voice note"
    )

    return (
        f"---\n"
        f'title: "{clean_title}"\n'
        f'date: "{ts.isoformat()}"\n'
        f'source_audio: "{clean_audio}"\n'
        f'inbox: "P01.01 Inbox"\n'
        f'category: "action_draft"\n'
        f'status: "inbox_draft"\n'
        f"tags:\n"
        f'  - "voice-inbox"\n'
        f'  - "action-draft"\n'
        f'  - "p01-01"\n'
        f"---\n\n"
        f"# Action Draft: {clean_title}\n\n"
        f"## Action Items\n\n"
        f"{bullet_lines}\n\n"
        f"## Transcribed Notes\n\n"
        f"{cleaned_text}\n\n"
        f"<details>\n"
        f"<summary>Raw Transcript</summary>\n\n"
        f"{raw_text_val}\n"
        f"</details>\n"
    )


def scan_inbox(
    inbox_dir: Path | str,
    proposals_dir: Path | str | None = None,
    archive_dir: Path | str | None = None,
    processor: VoiceInboxProcessor | None = None,
) -> list[VoiceMemoProposal]:
    """Convenience entrypoint scanning inbox directory and converting recordings to proposals."""
    inbox_path = Path(inbox_dir).resolve()
    target_proposals = (
        Path(proposals_dir).resolve()
        if proposals_dir is not None
        else (inbox_path / "proposals")
    )
    proc = processor or VoiceInboxProcessor()
    return proc.scan_inbox(
        inbox_dir=inbox_path,
        proposals_dir=target_proposals,
        archive_dir=archive_dir,
    )
