"""Offline US city lookup, with Nominatim only as a fallback."""
import re
from functools import lru_cache

import requests
import zipcodes


class LocationError(ValueError):
    pass


def _norm(city):
    city = re.sub(r"[.'\-]", " ", city.lower())
    city = re.sub(r"\bsaint\b", "st", city)
    city = re.sub(r"\bfort\b", "ft", city)
    return city.replace(" ", "")


@lru_cache(maxsize=1)
def _city_index():
    main, alias = {}, {}
    for z in zipcodes.list_all():
        if not z["lat"] or not z["long"]:
            continue
        point = (float(z["lat"]), float(z["long"]))
        main.setdefault((_norm(z["city"]), z["state"]), []).append(point)
        for other in z.get("acceptable_cities", []):
            alias.setdefault((_norm(other), z["state"]), []).append(point)
    return {k: (sum(p[0] for p in v) / len(v), sum(p[1] for p in v) / len(v))
            for k, v in {**alias, **main}.items()}


def city_coords(city, state):
    return _city_index().get((_norm(city), state.strip().upper()))


@lru_cache(maxsize=512)
def geocode(text):
    parts = [p.strip() for p in text.split(",")]
    if len(parts) == 2:
        found = city_coords(parts[0], parts[1])
        if found:
            return found
    try:
        r = requests.get("https://nominatim.openstreetmap.org/search",
                         params={"q": text, "countrycodes": "us", "format": "json", "limit": 1},
                         headers={"User-Agent": "fuel-optimizer-assessment"}, timeout=10)
        r.raise_for_status()
        results = r.json()
    except requests.RequestException as exc:
        raise ConnectionError("Geocoding service unavailable") from exc
    if not results:
        raise LocationError(f"Could not find a US location for '{text}'")
    return float(results[0]["lat"]), float(results[0]["lon"])
