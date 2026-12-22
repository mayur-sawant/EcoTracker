"""EcoTrackerService: the single entry point used by the UI and the REST API."""

from __future__ import annotations

import logging
import time
from datetime import datetime
from pathlib import Path

import pandas as pd
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from ecotracker import analytics, repository
from ecotracker.alerts import AlertPolicy, WebhookNotifier
from ecotracker.config import Settings, get_settings
from ecotracker.conservation import IUCNRegistry
from ecotracker.db import init_db, make_engine, make_session_factory, session_scope
from ecotracker.detection import DetectionContext, Detector, build_detector
from ecotracker.geo import format_coordinates, gps_from_exif, validate_coordinates
from ecotracker.imaging import encode_jpeg, exif_datetime, prepare_image, save_image
from ecotracker.logging_setup import configure_logging
from ecotracker.models import Alert, Sighting, local_now
from ecotracker.schemas import (
    AlertOut,
    ConservationInfo,
    IdentificationResult,
    SightingOut,
    SightingUpdate,
    SpeciesIdentification,
)

logger = logging.getLogger(__name__)

LOW_CONFIDENCE = 0.5


class EcoTrackerService:
    def __init__(
        self,
        settings: Settings,
        registry: IUCNRegistry,
        detector: Detector,
        session_factory: sessionmaker[Session],
        notifier: WebhookNotifier | None = None,
        policy: AlertPolicy | None = None,
    ):
        self.settings = settings
        self.registry = registry
        self.detector = detector
        self.session_factory = session_factory
        self.notifier = notifier or WebhookNotifier(settings.alert_webhook_url)
        self.policy = policy or AlertPolicy(settings.alert_min_status)

    # ------------------------------------------------------------------ setup

    @classmethod
    def create(
        cls,
        settings: Settings | None = None,
        api_key: str | None = None,
        engine: Engine | None = None,
        registry: IUCNRegistry | None = None,
        detector: Detector | None = None,
    ) -> EcoTrackerService:
        settings = settings or get_settings()
        settings.ensure_dirs()
        configure_logging(settings.log_file)
        engine = engine or make_engine(settings.resolved_database_url)
        init_db(engine)
        registry = registry or IUCNRegistry(settings.iucn_csv, settings.fuzzy_match_cutoff)
        detector = detector or build_detector(settings, registry, api_key=api_key)
        logger.info("EcoTracker service ready with detector %s", detector.name)
        return cls(settings, registry, detector, make_session_factory(engine))

    def session(self):
        return session_scope(self.session_factory)

    @property
    def is_demo(self) -> bool:
        return self.detector.name == "demo"

    # ----------------------------------------------------------- identification

    def identify(
        self,
        data: bytes,
        filename: str | None = None,
        *,
        latitude: float | None = None,
        longitude: float | None = None,
        observer: str | None = None,
        notes: str | None = None,
        observed_at: datetime | None = None,
        use_exif: bool = True,
        save: bool = True,
        use_cache: bool = True,
    ) -> IdentificationResult:
        """Run the full pipeline on one image and, by default, store the sighting."""
        started = time.perf_counter()
        warnings: list[str] = []
        label = filename or "upload"

        prepared = prepare_image(data, self.settings.max_image_mb)

        location_source = "none"
        if latitude is not None or longitude is not None:
            valid, message = validate_coordinates(latitude, longitude)
            if not valid:
                raise ValueError(message)
            location_source = "manual"
        elif use_exif:
            gps = gps_from_exif(prepared.exif)
            if gps:
                latitude, longitude = gps
                location_source = "exif"

        exif_time = exif_datetime(prepared.exif) if use_exif else None
        observed = observed_at or exif_time or local_now()

        with self.session() as session:
            identification, from_cache = self._identify_cached(
                session, prepared, latitude, longitude, observed, use_cache
            )
        logger.info("%s identified as %s (%.0f%%, cache=%s)", label,
                    identification.scientific_name, identification.confidence * 100, from_cache)

        conservation = self.registry.lookup(
            identification.scientific_name,
            identification.common_name,
            identification.estimated_iucn_status,
        )
        taxonomic_class = identification.taxonomic_class
        if taxonomic_class in {"", "Unknown"} and conservation.matched_scientific_name:
            taxonomic_class = (self.registry.taxonomic_class(conservation.matched_scientific_name)
                               or taxonomic_class)
            identification = identification.model_copy(update={"taxonomic_class": taxonomic_class})

        if not identification.is_known:
            warnings.append("No identifiable animal was found in this image.")
        elif identification.confidence < LOW_CONFIDENCE:
            warnings.append("Low confidence identification. Please verify it manually.")
        if conservation.match_type == "fuzzy":
            warnings.append(
                f"Matched to {conservation.matched_scientific_name} by approximate name."
            )
        elif conservation.match_type == "binomial":
            warnings.append(
                f"Subspecies matched to species record {conservation.matched_scientific_name}."
            )
        elif conservation.match_type == "ai_estimate":
            warnings.append("Species is not in the local IUCN dataset; status is an AI estimate.")
        if self.is_demo:
            warnings.append("Demo mode is active. Results are simulated.")

        result = IdentificationResult(
            identification=identification,
            conservation=conservation,
            from_cache=from_cache,
            detector=self.detector.name,
            latitude=latitude,
            longitude=longitude,
            location_source=location_source,
            observed_at=observed,
            warnings=warnings,
        )

        if save and identification.is_known:
            self._store(result, prepared, observer, notes, started)
        elif save:
            logger.info("%s not stored: no identifiable animal", label)
        return result

    def _identify_cached(self, session, prepared, latitude, longitude, observed,
                         use_cache) -> tuple[SpeciesIdentification, bool]:
        if use_cache:
            cached = repository.get_cached(session, prepared.sha256, self.detector.name)
            if cached is not None:
                return SpeciesIdentification.model_validate(cached), True
        context = DetectionContext(latitude=latitude, longitude=longitude, observed_at=observed)
        identification = self.detector.identify(encode_jpeg(prepared.image), "image/jpeg", context)
        if identification.is_known:
            repository.put_cached(session, prepared.sha256, self.detector.name,
                                  identification.model_dump())
        return identification, False

    def _store(self, result: IdentificationResult, prepared, observer, notes, started) -> None:
        identification, conservation = result.identification, result.conservation
        image_path = save_image(prepared, self.settings.images_dir)
        with self.session() as session:
            duplicate = repository.find_similar(
                session, prepared.dhash, self.settings.duplicate_hash_distance
            )
            if duplicate is not None:
                result.duplicate_of_id = duplicate.id
                result.warnings.append(
                    f"This photo looks like a duplicate of sighting #{duplicate.id}."
                )
            sighting = repository.add_sighting(
                session,
                observed_at=result.observed_at,
                common_name=identification.common_name,
                scientific_name=identification.scientific_name,
                taxonomic_class=identification.taxonomic_class or "Unknown",
                confidence=identification.confidence,
                individual_count=identification.individual_count,
                status=conservation.status,
                status_code=conservation.status_code,
                population=conservation.population,
                match_type=conservation.match_type,
                latitude=result.latitude,
                longitude=result.longitude,
                location_source=result.location_source,
                observer=(observer or "").strip() or None,
                notes=(notes or "").strip() or None,
                image_path=str(image_path),
                image_data=image_path.read_bytes(),
                image_sha256=prepared.sha256,
                image_dhash=prepared.dhash,
                duplicate_of_id=result.duplicate_of_id,
                detector=self.detector.name,
                details={
                    "identification": identification.model_dump(),
                    "conservation": conservation.model_dump(),
                    "from_cache": result.from_cache,
                    "image": {"width": prepared.width, "height": prepared.height,
                              "format": prepared.source_format},
                    "processing_ms": round((time.perf_counter() - started) * 1000),
                },
            )
            alert = self._maybe_alert(session, sighting, conservation)
            result.sighting = SightingOut.model_validate(sighting)
            result.alert = AlertOut.model_validate(alert) if alert else None
        logger.info("Stored sighting #%s (%s, %s)", result.sighting.id,
                    identification.common_name, conservation.status_code)

    def _maybe_alert(self, session, sighting: Sighting,
                     conservation: ConservationInfo) -> Alert | None:
        location = (format_coordinates(sighting.latitude, sighting.longitude)
                    if sighting.latitude is not None else None)
        decision = self.policy.evaluate(
            sighting.status_code, sighting.common_name, sighting.scientific_name,
            sighting.individual_count, conservation.match_type == "ai_estimate", location,
        )
        if decision is None:
            return None
        delivered = self.notifier.send(decision.level, decision.message, {
            "sighting_id": sighting.id, "status_code": sighting.status_code,
            "latitude": sighting.latitude, "longitude": sighting.longitude,
        }) if self.notifier.enabled else False
        logger.warning("ALERT [%s] %s", decision.level, decision.message)
        return repository.add_alert(session, sighting.id, decision.level, decision.message,
                                    delivered)

    # --------------------------------------------------------------- sightings

    def list_sightings(self, limit: int | None = None, offset: int = 0,
                       **filters) -> list[SightingOut]:
        with self.session() as session:
            return [SightingOut.model_validate(s)
                    for s in repository.list_sightings(session, limit, offset, **filters)]

    def count_sightings(self, **filters) -> int:
        with self.session() as session:
            return repository.count_sightings(session, **filters)

    def get_sighting(self, sighting_id: int) -> SightingOut | None:
        with self.session() as session:
            sighting = repository.get_sighting(session, sighting_id)
            return SightingOut.model_validate(sighting) if sighting else None

    def get_sighting_image(self, sighting_id: int) -> bytes | None:
        """Return the stored JPEG, using legacy file storage when still available."""
        with self.session() as session:
            sighting = repository.get_sighting(session, sighting_id)
            if sighting is None:
                return None
            if sighting.image_data:
                return sighting.image_data
            if sighting.image_path:
                path = Path(sighting.image_path)
                if path.is_file():
                    return path.read_bytes()
            return None

    def update_sighting(self, sighting_id: int, update: SightingUpdate) -> SightingOut | None:
        """Apply a reviewer correction; a changed species name re-runs the IUCN lookup."""
        changes = update.model_dump(exclude_unset=True, exclude_none=True)
        if "latitude" in changes or "longitude" in changes:
            valid, message = validate_coordinates(changes.get("latitude"), changes.get("longitude"))
            if not valid:
                raise ValueError(message)
        with self.session() as session:
            sighting = repository.get_sighting(session, sighting_id)
            if sighting is None:
                return None
            renamed = any(
                key in changes and changes[key] != getattr(sighting, key)
                for key in ("common_name", "scientific_name")
            )
            for key, value in changes.items():
                setattr(sighting, key, value.strip() if isinstance(value, str) else value)
            if "latitude" in changes:
                sighting.location_source = "manual"
            if renamed:
                info = self.registry.lookup(sighting.scientific_name, sighting.common_name)
                sighting.status = info.status
                sighting.status_code = info.status_code
                sighting.population = info.population
                sighting.match_type = info.match_type
                taxonomic_class = (self.registry.taxonomic_class(info.matched_scientific_name)
                                   if info.matched_scientific_name else None)
                if taxonomic_class:
                    sighting.taxonomic_class = taxonomic_class
                details = dict(sighting.details or {})
                details["corrected"] = True
                details["conservation"] = info.model_dump()
                sighting.details = details
            session.flush()
            logger.info("Updated sighting #%s: %s", sighting_id, sorted(changes))
            return SightingOut.model_validate(sighting)

    def delete_sighting(self, sighting_id: int) -> bool:
        with self.session() as session:
            sighting = repository.get_sighting(session, sighting_id)
            if sighting is None:
                return False
            image_path = sighting.image_path
            session.delete(sighting)
            session.flush()
            if image_path and not repository.image_in_use(session, image_path):
                Path(image_path).unlink(missing_ok=True)
        logger.info("Deleted sighting #%s", sighting_id)
        return True

    def sightings_frame(self, **filters) -> pd.DataFrame:
        with self.session() as session:
            return repository.sightings_frame(session, **filters)

    def stats(self, **filters) -> dict:
        frame = self.sightings_frame(**filters)
        summary = analytics.summarize(frame)
        summary["status_distribution"] = analytics.status_distribution(frame).to_dict("records")
        summary["top_species"] = analytics.top_species(frame).to_dict("records")
        summary["class_breakdown"] = analytics.class_breakdown(frame).to_dict("records")
        with self.session() as session:
            summary["open_alerts"] = repository.count_open_alerts(session)
        return summary

    def filter_options(self) -> dict[str, list[str]]:
        with self.session() as session:
            return {
                "status_codes": repository.distinct_values(session, Sighting.status_code),
                "classes": repository.distinct_values(session, Sighting.taxonomic_class),
                "observers": repository.distinct_values(session, Sighting.observer),
            }

    # ------------------------------------------------------------------ alerts

    def list_alerts(self, acknowledged: bool | None = None, limit: int = 200) -> list[AlertOut]:
        with self.session() as session:
            return [AlertOut.model_validate(a)
                    for a in repository.list_alerts(session, acknowledged, limit)]

    def acknowledge_alert(self, alert_id: int) -> AlertOut | None:
        with self.session() as session:
            alert = session.get(Alert, alert_id)
            if alert is None:
                return None
            alert.acknowledged = True
            session.flush()
            return AlertOut.model_validate(alert)

    def open_alert_count(self) -> int:
        with self.session() as session:
            return repository.count_open_alerts(session)
