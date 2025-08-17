from __future__ import annotations

import logging
from typing import Any

import httpx

logger = logging.getLogger("openmeteo")


OPEN_METEO_BASE = "https://air-quality-api.open-meteo.com/v1/air-quality"


async def fetch_pm25(lat: float, lon: float, hours: int, tz: str) -> dict[str, Any]:
    params = {
        "latitude": lat,
        "longitude": lon,
        "hourly": "pm2_5,pm10",
        "timezone": tz,
    }
    query = "&".join([f"{k}={v}" for k, v in params.items()])
    url = f"{OPEN_METEO_BASE}?{query}"
    logger.info("Open-Meteo request: %s", url)
    timeout = httpx.Timeout(20.0, connect=10.0)
    async with httpx.AsyncClient(timeout=timeout) as client:
        try:
            resp = await client.get(url)
        except httpx.HTTPError as exc:
            raise UpstreamError(f"Error contacting Open-Meteo: {exc}") from exc
    if resp.status_code >= 400:
        raise UpstreamError(
            f"Open-Meteo error {resp.status_code}: {resp.text[:200]}"
        )
    data = resp.json()
    hourly = data.get("hourly") or {}
    times = hourly.get("time") or []
    pm25_vals = hourly.get("pm2_5") or []
    pm10_vals = hourly.get("pm10") or []

    # Clip to requested window (last N hours)
    if hours and len(times) > hours:
        times = times[:hours]
        pm25_vals = pm25_vals[:hours]
        pm10_vals = pm10_vals[:hours]

    return {"time": times, "pm2_5": pm25_vals, "pm10": pm10_vals}


class UpstreamError(RuntimeError):
    pass


