from __future__ import annotations

import logging
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, Response

from ..clients.firms import union_sources_to_geojson, UpstreamError
from ..config import settings
from ..deps import BBoxParams, HoursParam
from ..utils.cache import make_ttl_cache
from ..utils.time import parse_firms_datetime, is_within_last_hours


router = APIRouter()
logger = logging.getLogger("hotspots")


_cache = make_ttl_cache(ttl_seconds=settings.CACHE_TTL_SECONDS, maxsize=64)


def _cache_key(hours: int, bbox: str, sources: tuple[str, ...]):
    return ("hotspots", hours, bbox, sources)


@router.get(
    "/hotspots",
    response_class=Response,
)
async def get_hotspots(
    hours: int = Query(settings.DEFAULT_HOURS, ge=1, le=168),
    bbox: str = Query(settings.TR_BBOX, description="west,south,east,north"),
):
    sources = (
        "VIIRS_NOAA21_NRT",
        "VIIRS_NOAA20_NRT",
        "VIIRS_SNPP_NRT",
    )

    # Validate via pydantic models
    HoursParam(hours=hours)
    BBoxParams(bbox=bbox)

    key = _cache_key(hours, bbox, sources)
    cached = _cache.get(key)
    if cached is not None:
        logger.info("Cache hit: hotspots %s", key)
        return Response(content=cached, media_type="application/geo+json")
    logger.info("Cache miss: hotspots %s", key)

    try:
        # days window to cover requested hours; round up
        days = max(1, (hours + 23) // 24)
        collection = await union_sources_to_geojson(
            sources=list(sources), map_key=settings.FIRMS_MAP_KEY, bbox=bbox, days=days
        )
    except UpstreamError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    # Apply hours filter now
    def within_hours(f: dict[str, Any]) -> bool:
        p = f["properties"]
        dt = parse_firms_datetime(p.get("acq_date", ""), p.get("acq_time_utc", "0000"))
        return is_within_last_hours(dt, hours)

    filtered_features = [f for f in collection.get("features", []) if within_hours(f)]
    filtered_collection = {"type": "FeatureCollection", "features": filtered_features}

    import json
    payload = json.dumps(filtered_collection)
    _cache.set(key, payload)
    return Response(content=payload, media_type="application/geo+json")


