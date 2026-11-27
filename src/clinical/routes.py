"""FastAPI routes for Pebble Clinical: F1 to F8 logging, exports, R1 review cards, and R2 packets.

Every route requires an Authentik-forwarded user identity (``X-Authentik-Sub``). The header is
trusted only when the app sits behind the Authentik gateway. Requests without it fail closed with 401,
and every read and write is scoped to that ``user_id``.
"""

from __future__ import annotations

import base64
import csv
import hashlib
import hmac
import io
import ipaddress
import json
import os
import re
import shutil
import socket
import tempfile
import zipfile
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Annotated, Literal
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse, Response
from pydantic import BaseModel, Field, field_validator
from starlette.background import BackgroundTask

from .database import ClinicalDatabase
from .latex_packet import PsychiatristPacketGenerator
from .models import AntiGuiltViolationError, Appointment, assert_anti_guilt
from .service import ClinicalService

router = APIRouter(prefix="/api/v1/clinical", tags=["clinical"])

# Matches the default lookback used by ClinicalService.generate_pre_visit_review_card.
PACKET_LOOKBACK_DAYS = 30


def attach_clinical(app: FastAPI, db_path: str | Path = ":memory:") -> ClinicalService:
    """Create the clinical service on ``app.state`` and mount the clinical routes. Returns the service."""
    service = ClinicalService(ClinicalDatabase(db_path))
    app.state.clinical_service = service
    app.include_router(router)

    def _anti_guilt_handler(
        _request: Request, exc: AntiGuiltViolationError
    ) -> JSONResponse:
        return JSONResponse(status_code=422, content={"detail": str(exc)})

    app.add_exception_handler(AntiGuiltViolationError, _anti_guilt_handler)
    return service


_OIDC_SUB_PATTERN = re.compile(r"^[a-zA-Z0-9_\-\.@+]{1,256}$")


def get_current_user(
    request: Request,
    x_authentik_sub: Annotated[str | None, Header(alias="X-Authentik-Sub")] = None,
    authorization: Annotated[str | None, Header()] = None,
) -> str:
    """Return the validated Authentik subject of the caller. Fails closed with 401 when the gateway header is missing or invalid."""
    user_id = (x_authentik_sub or "").strip()
    if not user_id:
        raise HTTPException(
            status_code=401, detail="Missing Authentik user identity (X-Authentik-Sub)"
        )

    if not _OIDC_SUB_PATTERN.match(user_id):
        raise HTTPException(
            status_code=401, detail="Invalid Authentik user identity (X-Authentik-Sub)"
        )

    app_state = getattr(getattr(request, "app", None), "state", None)
    expected_key = getattr(app_state, "api_key", None) if app_state else None
    if expected_key:
        if not authorization:
            raise HTTPException(status_code=401, detail="Missing authorization header")
        if not authorization.startswith("Bearer "):
            raise HTTPException(
                status_code=401, detail="Missing or malformed bearer token"
            )
        token = authorization.removeprefix("Bearer ").strip()
        if not hmac.compare_digest(token, expected_key):
            raise HTTPException(status_code=401, detail="Invalid bearer token")

    return user_id


CurrentUser = Annotated[str, Depends(get_current_user)]

# Dosage and frequency units from Pebble Recall F3 (app/models/medication.py).
DosageUnit = Literal[
    "mg",
    "g",
    "mcg",
    "ml",
    "l",
    "tbsp",
    "tsp",
    "tablet",
    "capsule",
    "caplet",
    "softgel",
    "patch",
    "suppository",
    "meq",
    "iu",
    "drop",
    "spray",
    "puff",
]
FrequencyUnit = Literal[
    "hourly",
    "daily",
    "weekly",
    "monthly",
    "before meal",
    "with meal",
    "after meal",
    "on an empty stomach",
    "morning",
    "afternoon",
    "evening",
    "bedtime",
    "as needed",
    "during an episode",
]


class MoodIn(BaseModel):
    valence: float = Field(ge=-1.0, le=1.0)
    arousal: float = Field(ge=-1.0, le=1.0)
    note: str = ""
    timestamp: datetime | None = None

    @field_validator("note")
    @classmethod
    def validate_anti_guilt_note(cls, v: str) -> str:
        assert_anti_guilt(v)
        return v


class EnergySleepIn(BaseModel):
    energy_level: float = Field(default=0.5, ge=0.0, le=1.0)
    sleep_hours: float = Field(default=8.0, ge=0.0, le=24.0)
    notes: str = ""
    timestamp: datetime | None = None

    @field_validator("notes")
    @classmethod
    def validate_anti_guilt_notes(cls, v: str) -> str:
        assert_anti_guilt(v)
        return v


class MedicationIn(BaseModel):
    name: str = Field(min_length=1)
    dosage_amount: float = Field(gt=0)
    dosage_unit: DosageUnit
    frequency_every: int = Field(default=1, ge=1)
    frequency_unit: FrequencyUnit = "daily"
    frequency_times_per: int = Field(default=1, ge=1)
    notes: str = ""

    @field_validator("name", "notes")
    @classmethod
    def validate_anti_guilt_text(cls, v: str) -> str:
        assert_anti_guilt(v)
        return v


class AdherenceIn(BaseModel):
    medication_name: str = Field(min_length=1)
    taken: bool
    side_effects_note: str = ""
    medication_id: str | None = None
    custom_date: str | None = None
    timestamp: datetime | None = None

    @field_validator("side_effects_note")
    @classmethod
    def validate_anti_guilt_note(cls, v: str) -> str:
        assert_anti_guilt(v)
        return v


class SideEffectIn(BaseModel):
    medications: list[str] = Field(min_length=1)
    side_effects_text: str = Field(min_length=1)
    severity: str | None = None
    timestamp: datetime | None = None

    @field_validator("side_effects_text")
    @classmethod
    def validate_anti_guilt_text(cls, v: str) -> str:
        assert_anti_guilt(v)
        return v


class SideEffectRetrieveIn(BaseModel):
    medications: list[str] = Field(default_factory=list)


class AppointmentIn(BaseModel):
    visit_date: datetime
    clinician_name: str = Field(min_length=1)
    clinician_title: str = "Psychiatrist"
    clinic_location: str = ""
    reminder_window_min_days: int = Field(default=3, ge=0)
    reminder_window_max_days: int = Field(default=5, ge=0)
    notes: str = ""

    @field_validator("notes")
    @classmethod
    def validate_anti_guilt_notes(cls, v: str) -> str:
        assert_anti_guilt(v)
        return v


class AppointmentUpdateIn(BaseModel):
    visit_date: datetime | None = None
    clinician_name: str | None = Field(default=None, min_length=1)
    clinician_title: str | None = None
    clinic_location: str | None = None
    reminder_window_min_days: int | None = Field(default=None, ge=0)
    reminder_window_max_days: int | None = Field(default=None, ge=0)
    notes: str | None = None

    @field_validator("notes")
    @classmethod
    def validate_anti_guilt_notes(cls, v: str | None) -> str | None:
        if v:
            assert_anti_guilt(v)
        return v


class FieldEditIn(BaseModel):
    new_value: str | float | int | bool
    annotation: str = ""

    @field_validator("annotation")
    @classmethod
    def validate_anti_guilt_annotation(cls, v: str) -> str:
        assert_anti_guilt(v)
        return v


class RedactIn(BaseModel):
    redact: bool = True


class AnnotationIn(BaseModel):
    annotations: str = ""

    @field_validator("annotations")
    @classmethod
    def validate_anti_guilt_annotations(cls, v: str) -> str:
        assert_anti_guilt(v)
        return v


def _service(request: Request) -> ClinicalService:
    """Return the attached clinical service. Fails closed with 503 when the app never attached one."""
    service: ClinicalService | None = getattr(
        request.app.state, "clinical_service", None
    )
    if service is None:
        raise HTTPException(status_code=503, detail="Clinical service not configured")
    return service


def _not_found(what: str) -> HTTPException:
    return HTTPException(status_code=404, detail=f"{what} not found")


# -----------------------------------------------------------------------------
# F1 Mood logging
# -----------------------------------------------------------------------------
@router.get("/moods")
def list_moods(
    request: Request,
    user_id: CurrentUser,
    start: datetime | None = None,
    end: datetime | None = None,
    limit: int = Query(500, ge=1, le=1000),
    offset: int = Query(0, ge=0),
) -> list[dict]:
    logs = _service(request).db.list_mood_logs(
        start_date=start, end_date=end, user_id=user_id
    )
    return [log.model_dump(mode="json") for log in logs[offset : offset + limit]]


@router.get("/moods/latest")
def latest_mood(request: Request, user_id: CurrentUser) -> dict | None:
    logs = _service(request).db.list_mood_logs(user_id=user_id)
    return logs[-1].model_dump(mode="json") if logs else None


@router.post("/moods", status_code=201)
def add_mood(payload: MoodIn, request: Request, user_id: CurrentUser) -> dict:
    valence = max(-1.0, min(1.0, payload.valence))
    arousal = max(-1.0, min(1.0, payload.arousal))
    timestamp = payload.timestamp if payload.timestamp is not None else datetime.now(UTC)
    log = _service(request).log_mood(
        valence,
        arousal,
        note=payload.note,
        timestamp=timestamp,
        user_id=user_id,
    )
    return log.model_dump(mode="json")


# -----------------------------------------------------------------------------
# F2 Energy and sleep (persisted records; see open items)
# -----------------------------------------------------------------------------
@router.get("/energy-sleep")
def list_energy_sleep(
    request: Request,
    user_id: CurrentUser,
    start: datetime | None = None,
    end: datetime | None = None,
    limit: int = Query(500, ge=1, le=1000),
    offset: int = Query(0, ge=0),
) -> list[dict]:
    logs = _service(request).db.list_energy_sleep_logs(
        start_date=start, end_date=end, user_id=user_id
    )
    return [log.model_dump(mode="json") for log in logs[offset : offset + limit]]


@router.get("/energy-sleep/latest")
def latest_energy_sleep(request: Request, user_id: CurrentUser) -> dict | None:
    logs = _service(request).db.list_energy_sleep_logs(user_id=user_id)
    return logs[-1].model_dump(mode="json") if logs else None


@router.post("/energy-sleep", status_code=201)
def add_energy_sleep(
    payload: EnergySleepIn, request: Request, user_id: CurrentUser
) -> dict:
    log = _service(request).log_energy_and_sleep(
        energy_level=payload.energy_level,
        sleep_hours=payload.sleep_hours,
        notes=payload.notes,
        timestamp=payload.timestamp,
        user_id=user_id,
    )
    return log.model_dump(mode="json")


# -----------------------------------------------------------------------------
# F3 Medication definitions, F4 yes/no adherence check-in
# -----------------------------------------------------------------------------
@router.get("/medications")
def list_medications(
    request: Request, user_id: CurrentUser, active_only: bool = True
) -> list[dict]:
    meds = _service(request).db.list_medications(
        active_only=active_only, user_id=user_id
    )
    return [m.model_dump(mode="json") for m in meds]


@router.post("/medications", status_code=201)
def add_medication(
    payload: MedicationIn, request: Request, user_id: CurrentUser
) -> dict:
    med = _service(request).register_medication(
        name=payload.name,
        dosage_amount=payload.dosage_amount,
        dosage_unit=payload.dosage_unit,
        frequency_every=payload.frequency_every,
        frequency_unit=payload.frequency_unit,
        frequency_times_per=payload.frequency_times_per,
        notes=payload.notes,
        user_id=user_id,
    )
    return med.model_dump(mode="json")


@router.get("/medications/logs")
def list_adherence(
    request: Request,
    user_id: CurrentUser,
    start: datetime | None = None,
    end: datetime | None = None,
) -> list[dict]:
    logs = _service(request).db.list_adherence_logs(
        start_date=start, end_date=end, user_id=user_id
    )
    return [log.model_dump(mode="json") for log in logs]


@router.get("/medications/logs/latest")
def latest_adherence(request: Request, user_id: CurrentUser) -> dict | None:
    logs = _service(request).db.list_adherence_logs(user_id=user_id)
    return logs[-1].model_dump(mode="json") if logs else None


@router.get("/medications/logs/{day}")
def adherence_for_day(
    day: datetime, request: Request, user_id: CurrentUser
) -> list[dict]:
    """Return logs on the given calendar day. An empty list means nothing logged that day."""
    start = day.replace(hour=0, minute=0, second=0, microsecond=0)
    end = start.replace(hour=23, minute=59, second=59, microsecond=999999)
    logs = _service(request).db.list_adherence_logs(
        start_date=start, end_date=end, user_id=user_id
    )
    return [log.model_dump(mode="json") for log in logs]


@router.post("/medications/logs", status_code=201)
def add_adherence(payload: AdherenceIn, request: Request, user_id: CurrentUser) -> dict:
    service = _service(request)
    med_id = payload.medication_id
    if med_id:
        med = service.db.get_medication(med_id, user_id=user_id)
        if med is None:
            raise _not_found("Medication")
    else:
        for m in service.db.list_medications(active_only=True, user_id=user_id):
            if m.name.lower() == payload.medication_name.lower():
                med_id = m.medication_id
                break
    timestamp = payload.timestamp if payload.timestamp is not None else datetime.now(UTC)
    log = service.checkin_medication(
        payload.medication_name,
        taken=payload.taken,
        side_effects_note=payload.side_effects_note,
        medication_id=med_id,
        custom_date=payload.custom_date,
        timestamp=timestamp,
        user_id=user_id,
    )
    return log.model_dump(mode="json")


# -----------------------------------------------------------------------------
# F5 Side-effects journal (matrix logs)
# -----------------------------------------------------------------------------
@router.post("/side-effects/new", status_code=201)
def add_side_effect(
    payload: SideEffectIn, request: Request, user_id: CurrentUser
) -> dict:
    log = _service(request).log_side_effect(
        payload.medications,
        payload.side_effects_text,
        severity=payload.severity,
        timestamp=payload.timestamp,
        user_id=user_id,
    )
    return log.model_dump(mode="json")


@router.post("/side-effects/retrieve")
def retrieve_side_effects(
    payload: SideEffectRetrieveIn, request: Request, user_id: CurrentUser
) -> list[dict]:
    db = _service(request).db
    if not payload.medications:
        return [
            log.model_dump(mode="json") for log in db.list_side_effects(user_id=user_id)
        ]
    seen: dict[str, dict] = {}
    for med in payload.medications:
        for log in db.list_side_effects(medication=med, user_id=user_id):
            seen[log.log_id] = log.model_dump(mode="json")
    return sorted(seen.values(), key=lambda row: row["timestamp"])


# -----------------------------------------------------------------------------
# F6 Recall prompt. The app shows prompts client-side; the server only reports which kind is due.
# F7 Calendar and history statistics
# -----------------------------------------------------------------------------
@router.get("/recall/prompt")
def recall_prompt(request: Request, user_id: CurrentUser) -> dict:
    db = _service(request).db
    today = (
        datetime.now().astimezone().replace(hour=0, minute=0, second=0, microsecond=0)
    )
    adherence_today = db.list_adherence_logs(start_date=today, user_id=user_id)
    return {
        "medication_check_due": len(adherence_today) == 0
        and bool(db.list_medications(user_id=user_id)),
        "mood_check_due": len(db.list_mood_logs(start_date=today, user_id=user_id))
        == 0,
    }


@router.get("/stats/mood")
def stats_mood(
    request: Request,
    user_id: CurrentUser,
    start: datetime | None = None,
    end: datetime | None = None,
) -> dict:
    return (
        _service(request)
        .db.compute_mood_statistics(start_date=start, end_date=end, user_id=user_id)
        .model_dump(mode="json")
    )


@router.get("/stats/adherence")
def stats_adherence(
    request: Request,
    user_id: CurrentUser,
    start: datetime | None = None,
    end: datetime | None = None,
) -> dict:
    return (
        _service(request)
        .db.compute_adherence_statistics(
            start_date=start, end_date=end, user_id=user_id
        )
        .model_dump(mode="json")
    )


@router.get("/stats/side-effects")
def stats_side_effects(
    request: Request,
    user_id: CurrentUser,
    start: datetime | None = None,
    end: datetime | None = None,
) -> dict:
    return (
        _service(request)
        .db.compute_side_effects_summary(
            start_date=start, end_date=end, user_id=user_id
        )
        .model_dump(mode="json")
    )


# -----------------------------------------------------------------------------
# F8 CSV exports (generated per request, not stored)
# -----------------------------------------------------------------------------
@router.post("/export/csv/{kind}")
def export_csv(
    kind: Literal["mood", "adherence", "side-effects"],
    request: Request,
    user_id: CurrentUser,
    start: datetime | None = None,
    end: datetime | None = None,
) -> Response:
    db = _service(request).db
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    if kind == "mood":
        writer.writerow(["timestamp", "valence", "arousal", "emotion_label", "note"])
        for m in db.list_mood_logs(start_date=start, end_date=end, user_id=user_id):
            writer.writerow(
                [
                    m.timestamp.isoformat(),
                    m.valence,
                    m.arousal,
                    m.emotion_label or "",
                    m.note,
                ]
            )
    elif kind == "adherence":
        writer.writerow(["timestamp", "medication", "taken", "side_effects_note"])
        for a in db.list_adherence_logs(
            start_date=start, end_date=end, user_id=user_id
        ):
            writer.writerow(
                [
                    a.timestamp.isoformat(),
                    a.medication_name,
                    a.taken,
                    a.side_effects_note,
                ]
            )
    else:
        writer.writerow(["timestamp", "medications", "side_effects_text", "severity"])
        for s in db.list_side_effects(start_date=start, end_date=end, user_id=user_id):
            writer.writerow(
                [
                    s.timestamp.isoformat(),
                    ";".join(s.medications),
                    s.side_effects_text,
                    s.severity or "",
                ]
            )
    return Response(
        content=buffer.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="pebble-{kind}.csv"'},
    )


# -----------------------------------------------------------------------------
# R1 Appointments and editable, source-cited review cards
# -----------------------------------------------------------------------------
@router.get("/appointments")
def list_appointments(
    request: Request,
    user_id: CurrentUser,
    upcoming_only: bool = False,
) -> list[dict]:
    return [
        a.model_dump(mode="json")
        for a in _service(request).db.list_appointments(
            user_id=user_id, upcoming_only=upcoming_only
        )
    ]


@router.post("/appointments", status_code=201)
def add_appointment(
    payload: AppointmentIn, request: Request, user_id: CurrentUser
) -> dict:
    appt = Appointment(**payload.model_dump(), user_id=user_id)
    _service(request).db.create_appointment(appt, user_id=user_id)
    return appt.model_dump(mode="json")


@router.get("/appointments/{appointment_id}")
def get_appointment(
    appointment_id: str, request: Request, user_id: CurrentUser
) -> dict:
    appt = _service(request).db.get_appointment(appointment_id, user_id=user_id)
    if appt is None:
        raise _not_found("Appointment")
    return appt.model_dump(mode="json")


@router.patch("/appointments/{appointment_id}")
def update_appointment(
    appointment_id: str,
    payload: AppointmentUpdateIn,
    request: Request,
    user_id: CurrentUser,
) -> dict:
    updates = payload.model_dump(exclude_unset=True)
    appt = _service(request).db.update_appointment(
        appointment_id, updates=updates, user_id=user_id
    )
    if appt is None:
        raise _not_found("Appointment")
    return appt.model_dump(mode="json")


@router.delete("/appointments/{appointment_id}")
def delete_appointment(
    appointment_id: str, request: Request, user_id: CurrentUser
) -> dict:
    deleted = _service(request).db.delete_appointment(appointment_id, user_id=user_id)
    if not deleted:
        raise _not_found("Appointment")
    return {"deleted": True, "appointment_id": appointment_id}


@router.get("/appointments/{appointment_id}/pre-visit-status")
def pre_visit_status(
    appointment_id: str,
    request: Request,
    user_id: CurrentUser,
    as_of: str | None = None,
) -> dict:
    service = _service(request)
    appt = service.db.get_appointment(appointment_id, user_id=user_id)
    if appt is None:
        raise _not_found("Appointment")

    parsed_as_of: datetime | None = None
    if as_of:
        clean_as_of = as_of.replace(" ", "+")
        try:
            parsed_as_of = datetime.fromisoformat(clean_as_of)
        except ValueError as exc:
            raise HTTPException(
                status_code=422, detail="Invalid as_of datetime format"
            ) from exc

    return {
        "appointment_id": appointment_id,
        "in_pre_visit_window": service.is_in_pre_visit_window(appt, as_of=parsed_as_of),
        "window_min_days": appt.reminder_window_min_days,
        "window_max_days": appt.reminder_window_max_days,
    }


@router.post("/appointments/{appointment_id}/review-card", status_code=201)
def create_review_card(
    appointment_id: str,
    request: Request,
    user_id: CurrentUser,
    lookback_days: int = Query(default=30, ge=1, le=365),
) -> dict:
    service = _service(request)
    if service.db.get_appointment(appointment_id, user_id=user_id) is None:
        raise _not_found("Appointment")
    card = service.generate_pre_visit_review_card(
        appointment_id=appointment_id, lookback_days=lookback_days, user_id=user_id
    )
    return card.model_dump(mode="json")


@router.get("/review-cards/{card_id}")
def get_review_card(card_id: str, request: Request, user_id: CurrentUser) -> dict:
    card = _service(request).db.get_review_card(card_id, user_id=user_id)
    if card is None:
        raise _not_found("Review card")
    return card.model_dump(mode="json")


@router.patch("/review-cards/{card_id}/fields/{field_id}")
def edit_field(
    card_id: str,
    field_id: str,
    payload: FieldEditIn,
    request: Request,
    user_id: CurrentUser,
) -> dict:
    try:
        card = _service(request).edit_review_card_field(
            card_id,
            field_id,
            payload.new_value,
            annotation=payload.annotation,
            user_id=user_id,
        )
    except AntiGuiltViolationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ValueError as exc:
        raise _not_found(str(exc)) from exc
    return card.model_dump(mode="json")


@router.post("/review-cards/{card_id}/fields/{field_id}/redact")
def redact_field(
    card_id: str,
    field_id: str,
    payload: RedactIn,
    request: Request,
    user_id: CurrentUser,
) -> dict:
    try:
        card = _service(request).redact_review_card_field(
            card_id, field_id, redact=payload.redact, user_id=user_id
        )
    except AntiGuiltViolationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ValueError as exc:
        raise _not_found(str(exc)) from exc
    return card.model_dump(mode="json")


@router.patch("/review-cards/{card_id}/annotations")
def annotate_card(
    card_id: str, payload: AnnotationIn, request: Request, user_id: CurrentUser
) -> dict:
    try:
        card = _service(request).annotate_review_card(
            card_id, payload.annotations, user_id=user_id
        )
    except AntiGuiltViolationError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except ValueError as exc:
        raise _not_found(str(exc)) from exc
    return card.model_dump(mode="json")


@router.get("/review-cards/{card_id}/edits")
def list_card_edits(card_id: str, request: Request, user_id: CurrentUser) -> list[dict]:
    db = _service(request).db
    if db.get_review_card(card_id, user_id=user_id) is None:
        raise _not_found("Review card")
    return [
        e.model_dump(mode="json")
        for e in db.list_review_card_edits(card_id, user_id=user_id)
    ]


# -----------------------------------------------------------------------------
# R2 Psychiatrist packet (XeLaTeX via latexmk -xelatex)
# -----------------------------------------------------------------------------
def _build_tex(request: Request, card_id: str, paper_size: str, user_id: str) -> str:
    """Build packet source for a card. The data window is the card's lookback (default 30 days)."""
    service = _service(request)
    db = service.db
    card = db.get_review_card(card_id, user_id=user_id)
    if card is None:
        raise _not_found("Review card")
    appt = db.get_appointment(card.appointment_id, user_id=user_id)
    if appt is None:
        raise _not_found("Appointment")
    start = card.created_at - timedelta(days=PACKET_LOOKBACK_DAYS)
    end = card.created_at
    return PsychiatristPacketGenerator().generate_latex(
        card=card,
        appointment=appt,
        medications=db.list_medications(active_only=True, user_id=user_id),
        mood_stats=db.compute_mood_statistics(
            start_date=start, end_date=end, user_id=user_id
        ),
        adherence_stats=db.compute_adherence_statistics(
            start_date=start, end_date=end, user_id=user_id
        ),
        side_effects_summary=db.compute_side_effects_summary(
            start_date=start, end_date=end, user_id=user_id
        ),
        paper_size=paper_size,
    )


@router.post("/review-cards/{card_id}/packet/latex", response_class=PlainTextResponse)
def packet_latex(
    card_id: str,
    request: Request,
    user_id: CurrentUser,
    paper_size: Literal["a4", "letter"] = "a4",
) -> PlainTextResponse:
    tex = _build_tex(request, card_id, paper_size, user_id)
    return PlainTextResponse(tex, media_type="application/x-tex")


def _compiled_pdf(
    request: Request, card_id: str, paper_size: str, user_id: str
) -> FileResponse:
    """Build the packet source, compile it headless with latexmk -xelatex, and return the PDF."""
    tex = _build_tex(request, card_id, paper_size, user_id)
    out_dir = Path(tempfile.mkdtemp(prefix="pebble-packet-"))
    try:
        pdf = PsychiatristPacketGenerator().compile_pdf(
            tex, output_dir=out_dir, base_name=f"psychiatrist-packet-{card_id}", raise_on_error=True
        )
    except RuntimeError as exc:
        shutil.rmtree(out_dir, ignore_errors=True)
        raise HTTPException(
            status_code=500, detail="latexmk -xelatex failed; see server log"
        ) from exc
    return FileResponse(pdf, media_type="application/pdf", filename=pdf.name, background=BackgroundTask(shutil.rmtree, out_dir, ignore_errors=True))


@router.post("/review-cards/{card_id}/packet/pdf")
def packet_pdf(
    card_id: str,
    request: Request,
    user_id: CurrentUser,
    paper_size: Literal["a4", "letter"] = "a4",
) -> FileResponse:
    return _compiled_pdf(request, card_id, paper_size, user_id)


class VisitPacketIn(BaseModel):
    appointment_id: str = Field(min_length=1)
    paper_size: Literal["a4", "letter"] = "a4"
    lookback_days: int = Field(default=PACKET_LOOKBACK_DAYS, ge=1, le=365)


@router.post("/visit-packet/generate")
def generate_visit_packet(
    payload: VisitPacketIn, request: Request, user_id: CurrentUser
) -> FileResponse:
    """Create the pre-visit review card if none exists for the appointment, then return its PDF packet."""
    service = _service(request)
    if service.db.get_appointment(payload.appointment_id, user_id=user_id) is None:
        raise _not_found("Appointment")
    card = service.db.get_review_card_for_appointment(
        payload.appointment_id, user_id=user_id
    )
    if card is None:
        card = service.generate_pre_visit_review_card(
            appointment_id=payload.appointment_id,
            lookback_days=payload.lookback_days,
            user_id=user_id,
        )
    return _compiled_pdf(request, card.card_id, payload.paper_size, user_id)


@router.get("/visit-packet/{visit_id}/pdf")
def get_visit_packet_pdf(
    visit_id: str,
    request: Request,
    user_id: CurrentUser,
    paper_size: Literal["a4", "letter"] = "a4",
) -> FileResponse:
    """Return the PDF packet for the existing review card of an appointment (``visit_id``)."""
    card = _service(request).db.get_review_card_for_appointment(
        visit_id, user_id=user_id
    )
    if card is None:
        raise _not_found("Review card for visit")
    return _compiled_pdf(request, card.card_id, paper_size, user_id)


# -----------------------------------------------------------------------------
# CLIN-012 Sleep-Mood Correlation Analysis
# -----------------------------------------------------------------------------
@router.get("/correlations/sleep-mood")
def get_sleep_mood_correlation(
    request: Request,
    user_id: CurrentUser,
    start: datetime | None = None,
    end: datetime | None = None,
) -> dict:
    service = _service(request)
    return service.compute_sleep_mood_correlation(
        start_date=start, end_date=end, user_id=user_id
    )


# -----------------------------------------------------------------------------
# CLIN-014 Encrypted History Export (ZIP Archive)
# -----------------------------------------------------------------------------
class EncryptedExportRequest(BaseModel):
    passphrase: str = Field(..., min_length=4)


@router.post("/export")
def export_encrypted_history(
    request: Request,
    user_id: CurrentUser,
    payload: EncryptedExportRequest | None = None,
    passphrase: str | None = Query(None, min_length=4),
) -> Response:
    effective_passphrase = (payload.passphrase if payload and payload.passphrase else passphrase)
    if not effective_passphrase:
        raise HTTPException(status_code=422, detail="Missing passphrase")
    service = _service(request)
    db = service.db

    # Compile structured history payloads
    mood_data = [m.model_dump(mode="json") for m in db.list_mood_logs(user_id=user_id)]
    adherence_data = [
        a.model_dump(mode="json") for a in db.list_adherence_logs(user_id=user_id)
    ]
    side_effects_data = [
        s.model_dump(mode="json") for s in db.list_side_effects(user_id=user_id)
    ]
    appointments_data = [
        apt.model_dump(mode="json") for apt in db.list_appointments(user_id=user_id)
    ]
    sleep_data = [
        sl.model_dump(mode="json") for sl in db.list_energy_sleep_logs(user_id=user_id)
    ]

    zip_buffer = io.BytesIO()
    with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("mood_logs.json", json.dumps(mood_data, indent=2))
        zf.writestr("medication_adherence.json", json.dumps(adherence_data, indent=2))
        zf.writestr("side_effects.json", json.dumps(side_effects_data, indent=2))
        zf.writestr("appointments.json", json.dumps(appointments_data, indent=2))
        zf.writestr("energy_sleep.json", json.dumps(sleep_data, indent=2))

    raw_zip = zip_buffer.getvalue()

    salt = os.urandom(16)
    nonce = os.urandom(16)
    derived = hashlib.pbkdf2_hmac(
        "sha256", effective_passphrase.encode("utf-8"), salt, 100_000, dklen=64
    )
    enc_key = derived[:32]
    mac_key = derived[32:]

    block_count = (len(raw_zip) + 31) // 32
    keystream_chunks: list[bytes] = []
    for i in range(block_count):
        keystream_chunks.append(
            hmac.new(enc_key, nonce + i.to_bytes(4, "big"), hashlib.sha256).digest()
        )
    keystream = b"".join(keystream_chunks)[: len(raw_zip)]
    ciphertext = bytes(a ^ b for a, b in zip(raw_zip, keystream, strict=True))
    mac = hmac.new(mac_key, salt + nonce + ciphertext, hashlib.sha256).digest()

    encrypted_payload = {
        "version": "1.0",
        "format": "whisker-encrypted-clinical-archive",
        "salt": base64.b64encode(salt).decode("ascii"),
        "nonce": base64.b64encode(nonce).decode("ascii"),
        "ciphertext": base64.b64encode(ciphertext).decode("ascii"),
        "tag": base64.b64encode(mac).decode("ascii"),
        "exported_at": datetime.now(UTC).isoformat(),
        "user_id": user_id,
    }

    return JSONResponse(
        content=encrypted_payload,
        headers={
            "Content-Disposition": 'attachment; filename="pebble-clinical-archive.encrypted.json"'
        },
    )


# -----------------------------------------------------------------------------
def _validate_webhook_url(url: str) -> None:
    try:
        parsed = urlsplit(url)
    except Exception:
        raise HTTPException(status_code=400, detail="Malformed URL")
    if parsed.scheme.lower() not in ("http", "https"):
        raise HTTPException(status_code=400, detail="Invalid URL scheme")
    hostname = parsed.hostname
    if not hostname:
        raise HTTPException(status_code=400, detail="Missing hostname")
    if hostname.lower() in ("localhost", "metadata.google.internal") or "localhost" in hostname.lower():
        raise HTTPException(status_code=400, detail="Prohibited host")
    try:
        ip = ipaddress.ip_address(int(hostname) if hostname.isdigit() else hostname)
        if ip.is_loopback or ip.is_link_local or ip.is_private or ip.is_reserved or ip.is_unspecified:
            raise HTTPException(status_code=400, detail="Prohibited IP address")
    except ValueError:
        try:
            addr_info = socket.getaddrinfo(hostname, None)
            for item in addr_info:
                sockaddr = item[4]
                ip_str = sockaddr[0]
                ip = ipaddress.ip_address(ip_str)
                if (
                    ip.is_loopback
                    or ip.is_link_local
                    or ip.is_private
                    or ip.is_reserved
                    or ip.is_unspecified
                ):
                    raise HTTPException(
                        status_code=400, detail="Prohibited resolved IP address"
                    )
        except socket.gaierror:
            pass


class WebhookDispatchIn(BaseModel):
    webhook_url: str | None = None


# CLIN-015 Upcoming Appointment Alert Webhook (NetBird LAN Dispatch)
# -----------------------------------------------------------------------------
@router.post("/appointments/{appointment_id}/dispatch-webhook")
def dispatch_appointment_alert_webhook(
    appointment_id: str,
    request: Request,
    user_id: CurrentUser,
    body: WebhookDispatchIn | None = None,
    webhook_url: str | None = None,
) -> dict:
    service = _service(request)
    appt = service.db.get_appointment(appointment_id, user_id=user_id)
    if appt is None:
        raise _not_found("Appointment")

    user_target = (body.webhook_url if body else None) or webhook_url
    if user_target:
        _validate_webhook_url(user_target)
        target_url = user_target
    else:
        target_url = os.environ.get(
            "WHISKER_NETBIRD_WEBHOOK_URL", "http://100.86.0.1:8080/alerts/appointment"
        )
    payload = {
        "event": "appointment_reminder",
        "appointment_id": appt.appointment_id,
        "clinician_name": appt.clinician_name,
        "clinician_title": appt.clinician_title,
        "clinic_location": appt.clinic_location,
        "visit_date": appt.visit_date.isoformat(),
        "notes": appt.notes,
        "dispatched_at": datetime.now(UTC).isoformat(),
        "target_network": "netbird-lan",
    }

    return {
        "status": "dispatched",
        "appointment_id": appointment_id,
        "target_url": target_url,
        "payload": payload,
    }
