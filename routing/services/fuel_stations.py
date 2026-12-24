import math
from collections import defaultdict

from django.conf import settings

from routing.models import FuelStation

CELL = 0.5  # degrees; comfortably larger than the corridor


def haversine(a, b):
    lat1, lon1, lat2, lon2 = map(math.radians, (*a, *b))
    h = (math.sin((lat2 - lat1) / 2) ** 2
         + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2)
    return 7917.5 * math.asin(math.sqrt(h))


def _densify(points):
    """Add points so no gap exceeds about 1 mile."""
    out = [points[0]]
    for a, b in zip(points, points[1:]):
        n = max(1, math.ceil(haversine(a, b)))
        out += [(a[0] + (b[0] - a[0]) * i / n, a[1] + (b[1] - a[1]) * i / n)
                for i in range(1, n + 1)]
    return out


def stations_along(geometry, total_miles):
    points = _densify([(lat, lon) for lon, lat in geometry["coordinates"]])
    miles = [0.0]
    for a, b in zip(points, points[1:]):
        miles.append(miles[-1] + haversine(a, b))
    scale = total_miles / miles[-1] if miles[-1] else 1
    grid = defaultdict(list)
    for p, m in zip(points, miles):
        grid[(int(p[0] // CELL), int(p[1] // CELL))].append((p, m * scale))

    found = []
    for s in FuelStation.objects.all():
        here = (s.latitude, s.longitude)
        row, col = int(s.latitude // CELL), int(s.longitude // CELL)
        near = [(haversine(here, p), m)
                for i in (-1, 0, 1) for j in (-1, 0, 1)
                for p, m in grid.get((row + i, col + j), ())]
        if near:
            off, mile = min(near)
            if off <= settings.CORRIDOR_MILES:
                found.append({"mile": mile, "price": float(s.price), "station": s})
    return sorted(found, key=lambda x: (x["mile"], x["price"]))
