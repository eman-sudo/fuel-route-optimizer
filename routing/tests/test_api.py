from unittest.mock import patch

from django.test import TestCase

from routing.models import FuelStation

URL = "/api/v1/route/optimize/"


class ApiTests(TestCase):
    def setUp(self):
        for i, lon in enumerate([-100, -94, -88]):
            FuelStation.objects.create(opis_id=i, name=f"S{i}", address="a", city="c",
                                       state="KS", price=3 + i / 10, latitude=39, longitude=lon)

    @patch("routing.views.geocode", return_value=(39, -100))
    @patch("routing.views.get_route")
    def test_multiple_stops_and_map(self, route, _):
        route.return_value = {"distance_miles": 900, "geometry": {
            "type": "LineString", "coordinates": [[-100, 39], [-84, 39]]}}
        r = self.client.post(URL, {"start_location": "A", "finish_location": "B"})
        self.assertEqual(r.status_code, 200, r.content)
        data = r.json()
        self.assertGreaterEqual(len(data["fuel_stops"]), 2)
        self.assertAlmostEqual(sum(s["gallons_purchased"] for s in data["fuel_stops"]), 90, 1)
        self.assertEqual(self.client.get(data["map_url"]).status_code, 200)

    def test_missing_field(self):
        self.assertEqual(self.client.post(URL, {}).status_code, 400)
