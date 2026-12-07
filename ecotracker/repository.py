"""Database queries. Functions take an open Session and never commit on their own."""

from __future__ import annotations

from datetime import datetime

import pandas as pd
from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import Session

from ecotracker.imaging import hamming_distance
from ecotracker.models import Alert, IdentificationCache, Sighting

SIGHTING_FRAME_COLUMNS = [
    "id", "created_at", "observed_at", "common_name", 
    "scientific_name", "taxonomic_class",
    "confidence", "individual_count", "status", "status_code", "population", "match_type",
    "latitude", "longitude", "location_source", "observer", "notes", "image_path",
    "image_sha256", "duplicate_of_id", "verified", "detector",
]



def _filtered(
    statement: Select,
    query: str | None = None,
    status_codes: list[str] | None = None,
    classes: list[str] | None = None,
    verified: bool | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
    observer: str | None = None,
) -> Select:
    if query:
        like = f"%{query.strip()}%"
        statement = statement.where(
            or_(Sighting.common_name.ilike(like), Sighting.scientific_name.ilike(like),
                Sighting.notes.ilike(like))
        )
    if status_codes:
        statement = statement.where(Sighting.status_code.in_(status_codes))
    if classes:
        statement = statement.where(Sighting.taxonomic_class.in_(classes))
    if verified is not None:
        statement = statement.where(Sighting.verified.is_(verified))
    if start is not None:
        statement = statement.where(Sighting.observed_at >= start)
    if end is not None:
        statement = statement.where(Sighting.observed_at <= end)
    if observer:
        statement = statement.where(Sighting.observer.ilike(f"%{observer.strip()}%"))
    return statement


def add_sighting(session: Session, **fields) -> Sighting:
    sighting = Sighting(**fields)
    session.add(sighting)
    session.flush()
    return sighting


def get_sighting(session: Session, sighting_id: int) -> Sighting | None:
    return session.get(Sighting, sighting_id)


def list_sightings(session: Session, limit: int | None = None, offset: int = 0,
                   **filters) -> list[Sighting]:
    statement = _filtered(select(Sighting), **filters).order_by(
        Sighting.observed_at.desc(), Sighting.id.desc()
    )
    if offset:
        statement = statement.offset(offset)
    if limit is not None:
        statement = statement.limit(limit)
    return list(session.scalars(statement))


def count_sightings(session: Session, **filters) -> int:
    statement = _filtered(select(func.count(Sighting.id)), **filters)
    return int(session.scalar(statement) or 0)


def sightings_frame(session: Session, **filters) -> pd.DataFrame:
    rows = [
        {column: getattr(sighting, column) for column in SIGHTING_FRAME_COLUMNS}
        for sighting in list_sightings(session, **filters)
    ]
    frame = pd.DataFrame(rows, columns=SIGHTING_FRAME_COLUMNS)
    if not frame.empty:
        frame["observed_at"] = pd.to_datetime(frame["observed_at"])
        frame["created_at"] = pd.to_datetime(frame["created_at"])
        frame["verified"] = frame["verified"].astype(bool)
    return frame


def find_similar(session: Session, dhash: str, max_distance: int,
                 recent: int = 1000) -> Sighting | None:
    """Closest recent sighting whose perceptual hash is within max_distance bits."""
    if not dhash:
        return None
    statement = (select(Sighting).where(Sighting.image_dhash != "")
                 .order_by(Sighting.id.desc()).limit(recent))
    best: tuple[int, Sighting] | None = None
    for sighting in session.scalars(statement):
        distance = hamming_distance(dhash, sighting.image_dhash)
        if distance <= max_distance and (best is None or distance < best[0]):
            best = (distance, sighting)
    return best[1] if best else None


def image_in_use(session: Session, image_path: str, exclude_id: int | None = None) -> bool:
    statement = select(func.count(Sighting.id)).where(Sighting.image_path == image_path)
    if exclude_id is not None:
        statement = statement.where(Sighting.id != exclude_id)
    return bool(session.scalar(statement))


def get_cached(session: Session, sha256: str, detector: str) -> dict | None:
    entry = session.get(IdentificationCache, (sha256, detector))
    return None if entry is None else dict(entry.payload)


def put_cached(session: Session, sha256: str, detector: str, payload: dict) -> None:
    session.merge(IdentificationCache(sha256=sha256, detector=detector, payload=payload))


def add_alert(session: Session, sighting_id: int, level: str, message: str,
              delivered: bool = False) -> Alert:
    alert = Alert(sighting_id=sighting_id, level=level, message=message, delivered=delivered)
    session.add(alert)
    session.flush()
    return alert


def list_alerts(session: Session, acknowledged: bool | None = None,
                limit: int = 200) -> list[Alert]:
    statement = select(Alert).order_by(Alert.created_at.desc(), Alert.id.desc()).limit(limit)
    if acknowledged is not None:
        statement = statement.where(Alert.acknowledged.is_(acknowledged))
    return list(session.scalars(statement))


def count_open_alerts(session: Session) -> int:
    return int(session.scalar(
        select(func.count(Alert.id)).where(Alert.acknowledged.is_(False))
    ) or 0)


def distinct_values(session: Session, column) -> list[str]:
    return [value for value in session.scalars(select(column).distinct().order_by(column))
            if value]
