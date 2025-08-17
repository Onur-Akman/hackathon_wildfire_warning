from __future__ import annotations

import logging
from typing import Any

import httpx

from ..utils.geojson import feature_collection, point_feature
from ..utils.time import parse_firms_datetime, is_within_last_hours


logger = logging.getLogger("firms")


FIRMS_BASE = "https://firms.modaps.eosdis.nasa.gov"


async def fetch_firms_area_csv(map_key: str, source: str, bbox: str, days: int) -> str:
    # Endpoint pattern from problem statement: /api/area/csv/{MAP_KEY}/{SOURCE}/{BBOX}/{DAYS}
    # This is appended to FIRMS_BASE
    path = f"/api/area/csv/{map_key}/{source}/{bbox}/{days}"
    url = f"{FIRMS_BASE}{path}"
    # Mask the key in logs to avoid leaking secrets in logs
    safe_url = url.replace(map_key, "***") if map_key else url
    logger.info("FIRMS request: %s", safe_url)
    timeout = httpx.Timeout(20.0, connect=10.0)
    async with httpx.AsyncClient(timeout=timeout) as client:
        try:
            resp = await client.get(url)
        except httpx.HTTPError as exc:
            raise UpstreamError(f"Error contacting FIRMS: {exc}") from exc
    if resp.status_code >= 400:
        raise UpstreamError(
            f"FIRMS error {resp.status_code}: {resp.text[:200]}"
        )
    return resp.text


def parse_firms_csv_to_features(csv_text: str, source: str) -> list[dict[str, Any]]:
    # CSV header example from FIRMS:
    # latitude,longitude,bright_ti4,scan,track,acq_date,acq_time,satellite,confidence,version,bright_ti5,frp,daynight
    features: list[dict[str, Any]] = []
    lines = [line.strip() for line in csv_text.splitlines() if line.strip()]
    if not lines:
        return features
    header = lines[0].split(",")
    # Build index map
    idx = {name: i for i, name in enumerate(header)}
    def get(row: list[str], key: str, default: str = "") -> str:
        i = idx.get(key)
        return row[i] if i is not None and i < len(row) else default

    for line in lines[1:]:
        row = line.split(",")
        try:
            lat = float(get(row, "latitude"))
            lon = float(get(row, "longitude"))
        except ValueError:
            continue

        acq_date = get(row, "acq_date")
        acq_time = get(row, "acq_time")
        satellite = get(row, "satellite")
        confidence = get(row, "confidence")
        frp = get(row, "frp")
        daynight = get(row, "daynight")

        props: dict[str, Any] = {
            "acq_date": acq_date,
            "acq_time_utc": acq_time.zfill(4),
            "satellite": satellite,
            "confidence": _coerce_number_or_str(confidence),
            "frp": _coerce_number_or_str(frp),
            "daynight": daynight,
            "source": source,
        }
        features.append(point_feature(lon, lat, props))

    return features


def _coerce_number_or_str(v: str) -> Any:
    try:
        if "." in v:
            return float(v)
        return int(v)
    except Exception:
        return v


def _bbox_filter(feature: dict[str, Any], bbox: tuple[float, float, float, float]) -> bool:
    west, south, east, north = bbox
    lon, lat = feature["geometry"]["coordinates"]
    return west <= lon <= east and south <= lat <= north


def _hours_filter(feature: dict[str, Any], hours: int) -> bool:
    p = feature["properties"]
    dt = parse_firms_datetime(p.get("acq_date", ""), p.get("acq_time_utc", "0000"))
    return is_within_last_hours(dt, hours)


def _dedupe_features(features: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen: set[tuple] = set()
    unique: list[dict[str, Any]] = []
    for f in features:
        lon, lat = f["geometry"]["coordinates"]
        p = f["properties"]
        key = (lat, lon, p.get("acq_date"), p.get("acq_time_utc"))
        if key in seen:
            continue
        seen.add(key)
        unique.append(f)
    return unique


async def union_sources_to_geojson(
    sources: list[str], map_key: str, bbox: str, days: int
) -> dict[str, Any]:
    # Fetch CSVs concurrently
    import asyncio

    async def fetch_one(src: str) -> tuple[str, str]:
        text = await fetch_firms_area_csv(map_key=map_key, source=src, bbox=bbox, days=days)
        return src, text

    tasks = [fetch_one(src) for src in sources]
    try:
        results = await asyncio.gather(*tasks)
    except Exception as exc:  # surface as upstream error
        raise UpstreamError(str(exc)) from exc

    features: list[dict[str, Any]] = []
    for src, csv_text in results:
        features.extend(parse_firms_csv_to_features(csv_text, source=src))

    # Filter by bbox and hours based on 'days' window implied by caller hours
    # But API contract says: apply bbox + hours filter (hours may be different than 'days').
    # We'll parse hours from 'days' as hours = days*24 when used from hotspots router we call with hours explicitly.
    # To keep this function generic, we won't apply hours filter here; it will be performed by router with explicit 'hours'.
    # However, applying bbox filter is safe if bbox provided; router will still apply too.
    west, south, east, north = [float(x) for x in bbox.split(",")]
    bbox_tuple = (west, south, east, north)
    features = [f for f in features if _bbox_filter(f, bbox_tuple)]

    features = _dedupe_features(features)
    return feature_collection(features)


class UpstreamError(RuntimeError):
    pass


