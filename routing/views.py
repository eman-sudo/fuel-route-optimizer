import uuid

from django.conf import settings
from django.core.cache import cache
from django.http import Http404
from django.shortcuts import render
from django.urls import reverse
from rest_framework.response import Response
from rest_framework.views import APIView

from .serializers import RouteRequestSerializer
from .services.fuel_stations import stations_along
from .services.geocoding import LocationError, geocode
from .services.optimizer import InfeasibleRouteError, optimize_fewer_stops
from .services.routing import NoRouteError, get_route

START_SEARCH_MILES = 50


class OptimizeView(APIView):
    def post(self, request):
        body = RouteRequestSerializer(data=request.data)
        body.is_valid(raise_exception=True)
        start = body.validated_data["start_location"]
        finish = body.validated_data["finish_location"]
        try:
            route = get_route(geocode(start), geocode(finish))
            total = route["distance_miles"]
            stations = stations_along(route["geometry"], total)
            nearby = [s for s in stations if s["mile"] <= START_SEARCH_MILES]
            if not nearby:
                raise InfeasibleRouteError("No fuel station near the start of the route")
            # The first fill happens at the cheapest station near the start
            first = min(nearby, key=lambda s: s["price"])
            usable = [{**first, "mile": 0.0, "actual_mile": first["mile"]}]
            usable += [s for s in stations if s["mile"] > first["mile"]]
            stops = optimize_fewer_stops(usable, total, settings.MAX_RANGE_MILES,
                                         settings.MPG, settings.STOP_PENALTY)
        except (LocationError, NoRouteError, InfeasibleRouteError) as exc:
            return Response({"error": str(exc)}, status=422)
        except ConnectionError as exc:
            return Response({"error": str(exc)}, status=502)

        plan_id = uuid.uuid4().hex
        result = {
            "route": {"start": start, "finish": finish,
                      "distance_miles": round(total, 1), "geometry": route["geometry"]},
            "vehicle": {"maximum_range_miles": settings.MAX_RANGE_MILES,
                        "fuel_efficiency_mpg": settings.MPG},
            "fuel_stops": [self._stop(s) for s in stops],
            "total_fuel_cost": round(sum(s["cost"] for s in stops), 2),
            "total_fuel_consumed_gallons": round(total / settings.MPG, 2),
            "map_url": request.build_absolute_uri(reverse("map", args=[plan_id])),
        }
        cache.set(f"plan:{plan_id}", result, 3600)
        return Response(result)

    @staticmethod
    def _stop(s):
        st = s["station"]
        return {"station_name": st.name, "address": st.address, "city": st.city,
                "state": st.state, "price_per_gallon": round(s["price"], 3),
                "distance_from_start": round(s.get("actual_mile", s["mile"]), 1),
                "gallons_purchased": round(s["gallons"], 2), "cost": round(s["cost"], 2),
                "coordinates": {"latitude": st.latitude, "longitude": st.longitude}}


def map_view(request, plan_id):
    plan = cache.get(f"plan:{plan_id}")
    if not plan:
        raise Http404("Map expired; run the request again")
    return render(request, "map.html", {"plan": plan})
