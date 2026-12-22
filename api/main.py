"""FastAPI application exposing the EcoTracker service.

Run with:  uvicorn api.main:app --reload
Docs at:   http://127.0.0.1:8000/docs
"""

from __future__ import annotations

import secrets
from datetime import datetime
from typing import Annotated

import pandas as pd
from fastapi import (
    Depends,
    FastAPI,
    File,
    Form,
    Header,
    HTTPException,
    Query,
    Request,
    Response,
    UploadFile,
    status,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from ecotracker import __version__, exporters
from ecotracker.detection import DetectionError
from ecotracker.imaging import ImageValidationError
from ecotracker.pipeline import EcoTrackerService
from ecotracker.schemas import AlertOut, IdentificationResult, SightingOut, SightingUpdate


def get_service(request: Request) -> EcoTrackerService:
    state = request.app.state
    if getattr(state, "service", None) is None:
        state.service = EcoTrackerService.create()
    return state.service


Service = Annotated[EcoTrackerService, Depends(get_service)]


def require_token(svc: Service, x_api_key: Annotated[str | None, Header()] = None) -> None:
    expected = svc.settings.api_token
    if expected and not (x_api_key and secrets.compare_digest(x_api_key, expected)):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or missing X-API-Key.")


def sighting_filters(
    q: str | None = None,
    status_code: Annotated[list[str] | None, Query()] = None,
    taxonomic_class: Annotated[list[str] | None, Query()] = None,
    verified: bool | None = None,
    start: datetime | None = None,
    end: datetime | None = None,
    observer: str | None = None,
) -> dict:
    return {"query": q, "status_codes": status_code, "classes": taxonomic_class,
            "verified": verified, "start": start, "end": end, "observer": observer}


Filters = Annotated[dict, Depends(sighting_filters)]
PROTECTED = [Depends(require_token)]


def create_app(service: EcoTrackerService | None = None) -> FastAPI:
    """Build the app. Pass a service in tests; otherwise one is created on first request."""
    app = FastAPI(
        title="EcoTracker API",
        version=__version__,
        description="AI wildlife identification, sighting records and conservation alerts.",
    )
    app.state.service = service
    app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"],
                       allow_headers=["*"])

    @app.get("/health", tags=["system"])
    def health(svc: Service) -> dict:
        return {"status": "ok", "version": __version__, "detector": svc.detector.name,
                "species_in_registry": len(svc.registry),
                "webhook_enabled": svc.notifier.enabled}

    @app.post("/api/v1/identify", response_model=IdentificationResult, tags=["identification"],
              dependencies=PROTECTED)
    async def identify(
        svc: Service,
        image: Annotated[UploadFile, File(description="Photo of an animal")],
        latitude: Annotated[float | None, Form()] = None,
        longitude: Annotated[float | None, Form()] = None,
        observer: Annotated[str | None, Form()] = None,
        notes: Annotated[str | None, Form()] = None,
        observed_at: Annotated[datetime | None, Form()] = None,
        save: Annotated[bool, Form()] = True,
    ) -> IdentificationResult:
        data = await image.read()
        try:
            return svc.identify(data, image.filename, latitude=latitude, longitude=longitude,
                                observer=observer, notes=notes, observed_at=observed_at,
                                save=save)
        except ImageValidationError as error:
            raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, str(error)) from error
        except ValueError as error:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)) from error
        except DetectionError as error:
            raise HTTPException(status.HTTP_502_BAD_GATEWAY, str(error)) from error

    @app.get("/api/v1/sightings", tags=["sightings"], dependencies=PROTECTED)
    def list_sightings(svc: Service, f: Filters,
                       limit: Annotated[int, Query(ge=1, le=500)] = 50,
                       offset: Annotated[int, Query(ge=0)] = 0) -> dict:
        return {"total": svc.count_sightings(**f), "limit": limit, "offset": offset,
                "items": svc.list_sightings(limit=limit, offset=offset, **f)}

    @app.get("/api/v1/sightings/export/geojson", tags=["sightings"], dependencies=PROTECTED)
    def export_geojson(svc: Service, f: Filters) -> JSONResponse:
        return JSONResponse(exporters.to_geojson(svc.sightings_frame(**f)),
                            media_type="application/geo+json")

    @app.get("/api/v1/sightings/{sighting_id}", response_model=SightingOut, tags=["sightings"],
             dependencies=PROTECTED)
    def get_sighting(sighting_id: int, svc: Service) -> SightingOut:
        sighting = svc.get_sighting(sighting_id)
        if sighting is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Sighting not found.")
        return sighting

    @app.get("/api/v1/sightings/{sighting_id}/image", tags=["sightings"],
             dependencies=PROTECTED)
    def get_sighting_image(sighting_id: int, svc: Service) -> Response:
        image = svc.get_sighting_image(sighting_id)
        if image is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Sighting image not found.")
        return Response(image, media_type="image/jpeg", headers={"Cache-Control": "private, max-age=3600"})

    @app.patch("/api/v1/sightings/{sighting_id}", response_model=SightingOut,
               tags=["sightings"], dependencies=PROTECTED)
    def update_sighting(sighting_id: int, update: SightingUpdate, svc: Service) -> SightingOut:
        try:
            sighting = svc.update_sighting(sighting_id, update)
        except ValueError as error:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(error)) from error
        if sighting is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Sighting not found.")
        return sighting

    @app.delete("/api/v1/sightings/{sighting_id}", status_code=status.HTTP_204_NO_CONTENT,
                tags=["sightings"], dependencies=PROTECTED)
    def delete_sighting(sighting_id: int, svc: Service) -> None:
        if not svc.delete_sighting(sighting_id):
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Sighting not found.")

    @app.get("/api/v1/stats", tags=["analytics"], dependencies=PROTECTED)
    def stats(svc: Service, f: Filters) -> dict:
        return svc.stats(**f)

    @app.get("/api/v1/species", tags=["reference"])
    def species(svc: Service, q: str = "",
                status_code: Annotated[list[str] | None, Query()] = None,
                taxonomic_class: Annotated[list[str] | None, Query()] = None,
                limit: Annotated[int, Query(ge=1, le=500)] = 100) -> list[dict]:
        frame = svc.registry.search(q, status_code, taxonomic_class).head(limit)
        return [
            {"scientific_name": row["Scientific_Name"], "common_name": row["Common_Name"],
             "status": row["Conservation_Status"], "status_code": row["Status_Code"],
             "taxonomic_class": row["Taxonomic_Class"],
             "population": None if pd.isna(row["Population"]) else int(row["Population"])}
            for row in frame.to_dict("records")
        ]

    @app.get("/api/v1/alerts", response_model=list[AlertOut], tags=["alerts"],
             dependencies=PROTECTED)
    def alerts(svc: Service, acknowledged: bool | None = None,
               limit: Annotated[int, Query(ge=1, le=500)] = 100) -> list[AlertOut]:
        return svc.list_alerts(acknowledged, limit)

    @app.post("/api/v1/alerts/{alert_id}/ack", response_model=AlertOut, tags=["alerts"],
              dependencies=PROTECTED)
    def acknowledge(alert_id: int, svc: Service) -> AlertOut:
        alert = svc.acknowledge_alert(alert_id)
        if alert is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "Alert not found.")
        return alert

    return app


app = create_app()
