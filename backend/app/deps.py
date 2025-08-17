from pydantic import BaseModel, Field, field_validator


class BBoxParams(BaseModel):
    bbox: str = Field(..., description="west,south,east,north")

    @field_validator("bbox")
    @classmethod
    def validate_bbox(cls, value: str) -> str:
        parts = value.split(",")
        if len(parts) != 4:
            raise ValueError("bbox must have 4 comma-separated numbers: west,south,east,north")
        try:
            floats = [float(p.strip()) for p in parts]
        except Exception as exc:  # noqa: B902
            raise ValueError("bbox values must be numbers") from exc
        west, south, east, north = floats
        if west >= east or south >= north:
            raise ValueError("bbox is invalid: west<east and south<north required")
        return ",".join([str(f) for f in floats])


class HoursParam(BaseModel):
    hours: int = Field(..., ge=1, le=168)


class LatLonHours(BaseModel):
    lat: float = Field(..., ge=-90, le=90)
    lon: float = Field(..., ge=-180, le=180)
    hours: int = Field(..., ge=1, le=168)


