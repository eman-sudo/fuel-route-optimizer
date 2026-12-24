import math

import requests
from django.conf import settings
from django.core.cache import cache


class NoRouteError(ValueError):
    pass


def _thin(points, spacing=1.0):
    """Keep about one [lon, lat] point per `spacing` miles: faster matching, smaller response."""
    kept = [points[0]]
    for p in points[1:-1]:
        x = (p[0] - kept[-1][0]) * math.cos(math.radians(p[1]))
        if math.hypot(x, p[1] - kept[-1][1]) * 69 >= spacing:
            kept.append(p)
    return kept + points[-1:]


def get_route(start, finish):
    """One OSRM call. Points are (lat, lon); OSRM wants lon,lat."""
    coords = f"{start[1]:.5f},{start[0]:.5f};{finish[1]:.5f},{finish[0]:.5f}"
    key = f"route:{coords}"
    if cached := cache.get(key):
        return cached
    try:
        r = requests.get(f"{settings.OSRM_URL}/route/v1/driving/{coords}",
                         params={"overview": "full", "geometries": "geojson"}, timeout=20)
        data = r.json()
    except (requests.RequestException, ValueError) as exc:
        raise ConnectionError("Routing service unavailable") from exc
    if data.get("code") == "NoRoute":
        raise NoRouteError("No driving route between these locations")
    if data.get("code") != "Ok":
        raise ConnectionError("Routing service returned an error")
    best = data["routes"][0]
    best["geometry"]["coordinates"] = _thin(best["geometry"]["coordinates"])
    route = {"distance_miles": best["distance"] / 1609.344, "geometry": best["geometry"]}
    cache.set(key, route, 86400)
    return route
