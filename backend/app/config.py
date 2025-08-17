import os
from dataclasses import dataclass, field
from dotenv import load_dotenv


load_dotenv()


def _parse_origins(origins_csv: str) -> list[str]:
    if not origins_csv:
        return []
    return [o.strip() for o in origins_csv.split(",") if o.strip()]


@dataclass
class Settings:
    FIRMS_MAP_KEY: str = os.getenv("FIRMS_MAP_KEY", "")
    TR_BBOX: str = os.getenv("TR_BBOX", "26,36,45,42")
    DEFAULT_HOURS: int = int(os.getenv("DEFAULT_HOURS", "72"))
    TZ: str = os.getenv("TZ", "Europe/Istanbul")
    CACHE_TTL_SECONDS: int = int(os.getenv("CACHE_TTL_SECONDS", "300"))
    ALLOWED_ORIGINS: list[str] = field(
        default_factory=lambda: _parse_origins(
            os.getenv(
                "ALLOWED_ORIGINS",
                "http://localhost:3000,https://localhost:3000,http://127.0.0.1:3000",
            )
        )
    )


settings = Settings()


