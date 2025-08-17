from __future__ import annotations

import json
import logging

from fastapi import APIRouter, HTTPException, Query, Response

from ..clients.openmeteo import fetch_pm25 as om_fetch_pm25, UpstreamError
from ..config import settings
from ..deps import LatLonHours
from ..utils.cache import make_ttl_cache


router = APIRouter()
logger = logging.getLogger("pm25")


_cache = make_ttl_cache(ttl_seconds=settings.CACHE_TTL_SECONDS, maxsize=128)


def _cache_key(lat: float, lon: float, hours: int):
    return ("pm25", round(lat, 4), round(lon, 4), hours)


@router.get(
    "/pm25",
    response_class=Response,
    summary="PM2.5 and PM10 hourly time series",
    description=(
        "Returns hourly PM2.5 and PM10 for a given point.\n\n"
        "Examples (lat, lon):\n"
        "- Istanbul: 41.01, 28.97\n"
        "- Ankara: 39.92, 32.85\n"
        "- Izmir: 38.42, 27.14\n"
        "- Antalya: 36.89, 30.71\n"
    ),
)
async def get_pm25(
    lat: float = Query(
        ..., ge=-90, le=90,
        description=(
            "Latitude in decimal degrees.\n"
            "Examples: Istanbul 41.01, Ankara 39.92, Izmir 38.42, Antalya 36.89"
        ),
    ),
    lon: float = Query(
        ..., ge=-180, le=180,
        description=(
            "Longitude in decimal degrees.\n"
            "Examples: Istanbul 28.97, Ankara 32.85, Izmir 27.14, Antalya 30.71"
        ),
    ),
    hours: int = Query(
        48, ge=1, le=168,
        description="Number of hours to return (1-168). Default: 48",
    ),
):
    LatLonHours(lat=lat, lon=lon, hours=hours)

    key = _cache_key(lat, lon, hours)
    cached = _cache.get(key)
    if cached is not None:
        logger.info("Cache hit: pm25 %s", key)
        return Response(content=cached, media_type="application/json")
    logger.info("Cache miss: pm25 %s", key)

    try:
        data = await om_fetch_pm25(lat=lat, lon=lon, hours=hours, tz=settings.TZ)
    except UpstreamError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    payload = json.dumps(data)
    _cache.set(key, payload)
    return Response(content=payload, media_type="application/json")


