"""SQLAlchemy ORM tables."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Integer, LargeBinary, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from ecotracker.db import Base


def local_now() -> datetime:
    """Naive local time, matching the clock cameras write into EXIF."""
    return datetime.now().replace(microsecond=0)


class Sighting(Base):
    __tablename__ = "sightings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=local_now, index=True)
    observed_at: Mapped[datetime] = mapped_column(DateTime, default=local_now, index=True)

    common_name: Mapped[str] = mapped_column(String(200), index=True)
    scientific_name: Mapped[str] = mapped_column(String(200), index=True)
    taxonomic_class: Mapped[str] = mapped_column(String(100), default="Unknown")
    confidence: Mapped[float] = mapped_column(Float, default=0.0)
    individual_count: Mapped[int] = mapped_column(Integer, default=1)

    status: Mapped[str] = mapped_column(String(50), default="Not Evaluated")
    status_code: Mapped[str] = mapped_column(String(4), default="NE", index=True)
    population: Mapped[int | None] = mapped_column(Integer, nullable=True)
    match_type: Mapped[str] = mapped_column(String(20), default="none")

    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    location_source: Mapped[str] = mapped_column(String(20), default="none")

    observer: Mapped[str | None] = mapped_column(String(120), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    image_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    image_data: Mapped[bytes | None] = mapped_column(LargeBinary, nullable=True, deferred=True)
    image_sha256: Mapped[str] = mapped_column(String(64), index=True)
    image_dhash: Mapped[str] = mapped_column(String(16), default="")
    duplicate_of_id: Mapped[int | None] = mapped_column(
        ForeignKey("sightings.id", ondelete="SET NULL"), nullable=True
    )

    verified: Mapped[bool] = mapped_column(Boolean, default=False)
    detector: Mapped[str] = mapped_column(String(50), default="unknown")
    details: Mapped[dict] = mapped_column(JSON, default=dict)

    alerts: Mapped[list[Alert]] = relationship(
        back_populates="sighting", cascade="all, delete-orphan", passive_deletes=True
    )


class Alert(Base):
    __tablename__ = "alerts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    sighting_id: Mapped[int] = mapped_column(
        ForeignKey("sightings.id", ondelete="CASCADE"), index=True
    )
    created_at: Mapped[datetime] = mapped_column(DateTime, default=local_now, index=True)
    level: Mapped[str] = mapped_column(String(20))
    message: Mapped[str] = mapped_column(Text)
    acknowledged: Mapped[bool] = mapped_column(Boolean, default=False)
    delivered: Mapped[bool] = mapped_column(Boolean, default=False)

    sighting: Mapped[Sighting] = relationship(back_populates="alerts")


class IdentificationCache(Base):
    __tablename__ = "identification_cache"

    sha256: Mapped[str] = mapped_column(String(64), primary_key=True)
    detector: Mapped[str] = mapped_column(String(100), primary_key=True)
    payload: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=local_now)
