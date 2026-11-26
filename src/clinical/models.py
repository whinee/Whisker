"""Domain models and anti-guilt UX data structures for Whisker Pebble Clinical suite."""

from __future__ import annotations

import math
import uuid
from datetime import UTC, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

PROHIBITED_GUILT_TERMS: frozenset[str] = frozenset(
    {
        "streak",
        "streaks",
        "consecutive",
        "you missed",
        "missed days",
        "shame",
        "failure",
        "broken streak",
        "unproductive",
        "bad habit",
        "penalty",
        "days lost",
        "inactivity penalty",
    }
)


class AntiGuiltViolationError(ValueError):
    """Raised when an anti-guilt design rule is violated by introducing streaks or shame indicators."""


def assert_anti_guilt(text: str) -> None:
    """Validate that human-facing text contains zero guilt, streak, or shame indicators."""
    lower_text = text.lower()
    for term in PROHIBITED_GUILT_TERMS:
        if term in lower_text:
            raise AntiGuiltViolationError(
                f"Prohibited guilt/streak term detected in clinical copy: '{term}'"
            )


# Russell Circumplex Emotion Coordinate Mapping (-1.0 to +1.0)
# Ported clean-room from Pebble Recall 41.33 and normalized to [-1.0, 1.0] interval.
EMOTION_COORDINATES: dict[str, tuple[float, float]] = {
    # Unpleasant + High Activation
    "panicked": (-0.80, 0.90),
    "terrified": (-0.90, 0.80),
    "stressed": (-0.70, 0.60),
    "angry": (-0.80, 0.70),
    "anxious": (-0.60, 0.50),
    "tense": (-0.50, 0.40),
    # Unpleasant + Mid Activation
    "frustrated": (-0.60, 0.10),
    "irritable": (-0.50, 0.00),
    "upset": (-0.60, -0.10),
    "distressed": (-0.70, 0.00),
    "worried": (-0.50, 0.10),
    # Unpleasant + Low Activation
    "sad": (-0.60, -0.40),
    "miserable": (-0.80, -0.60),
    "depressed": (-0.70, -0.70),
    "lethargic": (-0.50, -0.80),
    "exhausted": (-0.40, -0.80),
    "drained": (-0.50, -0.70),
    "withdrawn": (-0.60, -0.50),
    "empty": (-0.70, -0.60),
    # Neutral
    "indifferent": (0.00, -0.20),
    "numb": (-0.10, -0.60),
    # Pleasant + Low Activation
    "calm": (0.40, -0.50),
    "serene": (0.50, -0.60),
    "relaxed": (0.50, -0.40),
    "content": (0.60, -0.30),
    "at ease": (0.40, -0.40),
    # Pleasant + Mid Activation
    "pleased": (0.60, 0.00),
    "cheerful": (0.60, 0.20),
    "happy": (0.70, 0.10),
    "grateful": (0.60, -0.10),
    "hopeful": (0.50, 0.10),
    # Pleasant + High Activation
    "excited": (0.70, 0.70),
    "elated": (0.80, 0.60),
    "energized": (0.60, 0.70),
    "motivated": (0.50, 0.60),
    "enthusiastic": (0.70, 0.60),
}


class EmotionResult(BaseModel):
    """Result of mapping 2D valence/arousal coordinates to nearest circumplex emotion descriptors."""

    model_config = ConfigDict(frozen=True)

    status: Literal["found", "fallback", "error"]
    valence: float
    arousal: float
    closest_emotions: list[str] = Field(default_factory=list)
    message: str = ""


def get_closest_emotions(
    valence: float,
    arousal: float,
    top_n: int = 3,
    threshold: float = 0.50,
    allow_legacy_scale: bool = False,
) -> EmotionResult:
    """
    Map 2D valence and arousal point (-1.0 to +1.0) to nearest circumplex emotion descriptors.

    Expects inputs on the [-1.0, 1.0] scale. When allow_legacy_scale=True, coordinates on [0, 100] are normalized.
    If input is invalid, non-numeric, or outside valid boundaries, returns status='error' with neutral coordinates (0.0, 0.0).
    """
    try:
        v = float(valence)
        a = float(arousal)
    except (ValueError, TypeError):
        return EmotionResult(
            status="error",
            valence=0.0,
            arousal=0.0,
            message="Non-numeric coordinates provided",
        )

    if (
        allow_legacy_scale
        and (v > 1.0 or v < -1.0 or a > 1.0 or a < -1.0)
        and (0.0 <= v <= 100.0 and 0.0 <= a <= 100.0)
    ):
        v = (v - 50.0) / 50.0
        a = (a - 50.0) / 50.0

    if not (-1.0 <= v <= 1.0 and -1.0 <= a <= 1.0):
        return EmotionResult(
            status="error",
            valence=0.0,
            arousal=0.0,
            message="Coordinates outside [-1.0, 1.0] boundary",
        )

    distances: list[tuple[str, float]] = []
    for word, (ref_v, ref_a) in EMOTION_COORDINATES.items():
        dist = math.sqrt((ref_v - v) ** 2 + (ref_a - a) ** 2)
        distances.append((word, dist))

    distances.sort(key=lambda item: item[1])
    within_thresh = [word for word, dist in distances if dist <= threshold]

    if within_thresh:
        return EmotionResult(
            status="found",
            valence=v,
            arousal=a,
            closest_emotions=within_thresh[:top_n],
            message=f"Matched {len(within_thresh[:top_n])} candidate emotions within distance threshold {threshold}",
        )

    return EmotionResult(
        status="fallback",
        valence=v,
        arousal=a,
        closest_emotions=[],
        message=f"No emotion word within distance threshold {threshold}; fallback coordinate recorded",
    )


class Dosage(BaseModel):
    """Medication dosage definition."""

    amount: float
    unit: str


class Frequency(BaseModel):
    """Medication schedule frequency."""

    every: int = 1
    unit: str = "daily"
    times_per: int = 1


class Medication(BaseModel):
    """Medication definition and schedule."""

    medication_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str = "default"
    name: str
    dosage: Dosage
    frequency: Frequency
    is_active: bool = True
    notes: str = ""
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    @field_validator("name", "notes")
    @classmethod
    def validate_anti_guilt_med(cls, v: str) -> str:
        assert_anti_guilt(v)
        return v


class MoodLog(BaseModel):
    """Single 2D mood tracking entry."""

    log_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str = "default"
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))
    valence: float = Field(ge=-1.0, le=1.0)
    arousal: float = Field(ge=-1.0, le=1.0)
    emotion_label: str | None = None
    note: str = ""
    energy: float | None = None
    sleep_hours: float | None = None
    custom_date: str | None = None

    @field_validator("valence", "arousal")
    @classmethod
    def validate_bounds(cls, v: float) -> float:
        if not (-1.0 <= v <= 1.0):
            raise ValueError(
                "Valence and arousal coordinates must be between -1.0 and +1.0"
            )
        return v

    @field_validator("note")
    @classmethod
    def validate_anti_guilt_note(cls, v: str) -> str:
        assert_anti_guilt(v)
        return v


class MedicationAdherenceLog(BaseModel):
    """Low-friction yes/no medication adherence log entry."""

    log_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str = "default"
    medication_id: str | None = None
    medication_name: str
    taken: bool
    side_effects_note: str = ""
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))
    custom_date: str | None = None

    @field_validator("side_effects_note")
    @classmethod
    def validate_anti_guilt_side_effects(cls, v: str) -> str:
        assert_anti_guilt(v)
        return v


class SideEffectLog(BaseModel):
    """Matrix side effects journal entry associating symptoms with medications."""

    log_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str = "default"
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))
    medications: list[str] = Field(default_factory=list)
    side_effects_text: str
    severity: str | None = None
    custom_date: str | None = None

    @field_validator("side_effects_text")
    @classmethod
    def validate_anti_guilt_side_effects_text(cls, v: str) -> str:
        assert_anti_guilt(v)
        return v


class EnergySleepLog(BaseModel):
    """Energy and sleep persistence record satisfying Pebble Recall gap requirements."""

    log_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str = "default"
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))
    energy_level: float = Field(default=0.5, ge=0.0, le=1.0)
    sleep_hours: float = Field(default=8.0, ge=0.0, le=24.0)
    notes: str = ""
    custom_date: str | None = None

    @field_validator("notes")
    @classmethod
    def validate_anti_guilt_energy_notes(cls, v: str) -> str:
        assert_anti_guilt(v)
        return v


class Appointment(BaseModel):
    """Clinical appointment metadata driving 3-5 day pre-visit packet generation."""

    appointment_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str = "default"
    visit_date: datetime
    clinician_name: str
    clinician_title: str = "Psychiatrist"
    clinic_location: str = ""
    reminder_window_min_days: int = 3
    reminder_window_max_days: int = 5
    notes: str = ""
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))

    @field_validator("notes")
    @classmethod
    def validate_anti_guilt_appointment_notes(cls, v: str) -> str:
        assert_anti_guilt(v)
        return v


class SourceCitation(BaseModel):
    """Source-citation metadata ensuring every metric traces back to underlying data tables."""

    section_name: str
    table_source: str
    date_range_start: str
    date_range_end: str
    record_count: int
    query_description: str = ""

    def citation_label(self) -> str:
        """Render standard readable source citation string."""
        return f"[Source: {self.table_source} | {self.date_range_start} to {self.date_range_end} | N={self.record_count}]"


class ReviewCardField(BaseModel):
    """Single editable observation inside WhiskerWork pre-visit review card."""

    field_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    section: str
    label: str
    original_value: Any
    edited_value: Any
    is_edited: bool = False
    annotation: str = ""
    is_redacted: bool = False
    source_citation: SourceCitation | None = None
    wcag_accessible_label: str = ""


class ReviewCardEditEntry(BaseModel):
    """Audit record for one edit. Keeps the value that was replaced so the change can be traced."""

    edit_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str = "default"
    card_id: str
    field_id: str
    previous_value: Any
    new_value: Any
    annotation: str = ""
    timestamp: datetime = Field(default_factory=lambda: datetime.now(UTC))


class ClinicalReviewCardIn(BaseModel):
    """Inbound data structure for saving a clinical review card."""

    card_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    appointment_id: str
    user_id: str = "default"
    title: str = "Clinical Review Card"
    status: str = "pending"
    observations: dict[str, Any] = Field(default_factory=dict)
    general_annotations: list[str] = Field(default_factory=list)


class WhiskerWorkReviewCard(BaseModel):
    """Pre-visit review card in WhiskerWork allowing Lyra to edit, redact, or annotate observations."""

    card_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    user_id: str = "default"
    appointment_id: str
    title: str = "Pre-Visit Clinical Review Card"
    status: str = "review_ready"
    created_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(UTC))
    fields: list[ReviewCardField] = Field(default_factory=list)
    general_annotations: str = ""
    source_citations: list[SourceCitation] = Field(default_factory=list)
    edit_history: list[ReviewCardEditEntry] = Field(default_factory=list)


# Aliases for domain models
MoodEntry = MoodLog
MedicationLog = MedicationAdherenceLog
VisitPacket = WhiskerWorkReviewCard


class MoodStatistics(BaseModel):
    """Aggregated mood statistics with linear regression trends and Pearson correlations."""

    record_count: int
    mean_valence: float = 0.0
    stdev_valence: float = 0.0
    min_valence: float = 0.0
    max_valence: float = 0.0
    mean_arousal: float = 0.0
    stdev_arousal: float = 0.0
    min_arousal: float = 0.0
    max_arousal: float = 0.0
    regression_slope: float = 0.0
    regression_intercept: float = 0.0
    regression_trend: str = "insufficient_data"
    r_squared: float = 0.0
    correlation_valence_arousal: float | None = None
    correlation_valence_time: float | None = None
    correlation_arousal_time: float | None = None
    source_citation: SourceCitation
    accessible_summary: str = ""


class AdherenceStatistics(BaseModel):
    """Anti-guilt medication adherence statistics with factual counts and zero shame copy."""

    total_logged: int = 0
    taken_count: int = 0
    not_taken_count: int = 0
    adherence_rate: float | None = None
    per_medication: dict[str, dict[str, Any]] = Field(default_factory=dict)
    entries_with_side_effects: int = 0
    source_citation: SourceCitation


class SideEffectSummary(BaseModel):
    """Aggregated side effects and somatic observation matrix."""

    total_entries: int = 0
    entries_by_medication: dict[str, list[str]] = Field(default_factory=dict)
    common_notes: list[tuple[str, int]] = Field(default_factory=list)
    source_citation: SourceCitation
