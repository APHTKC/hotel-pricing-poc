from pathlib import Path

import yaml

from app.models import Hotel
from config.loader import load_hotels


def resolve_ota_hotels(path: Path, daily: list[Hotel], requested: set[str]) -> dict[str, Hotel]:
    """Resolve only requested catalog IDs, keeping direct schedules independent."""
    hotels = {h.id: h for h in daily if h.id in requested}
    missing = requested - hotels.keys()
    candidates = path.with_name("hotels.candidates.yaml")
    if missing and candidates.is_file():
        hotels.update({h.id: h for h in load_hotels(candidates) if h.id in missing})
    return hotels


def load_ota_property_mappings(
    path: Path, platform: str
) -> tuple[bool, dict[str, str]]:
    """Load one provider's enable flag and hotel-to-property mappings."""
    if not path.exists():
        return False, {}
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    provider = (raw.get("providers") or {}).get(platform) or {}
    properties = {
        str(hotel_id): str(property_id).strip()
        for hotel_id, property_id in (provider.get("properties") or {}).items()
        if str(property_id).strip()
    }
    return bool(provider.get("enabled", False)), properties
