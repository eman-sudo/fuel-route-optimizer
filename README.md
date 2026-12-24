# Fuel route optimizer

## Run
    python -m venv .venv
    source .venv/bin/activate        # Windows: .venv\Scripts\activate
    pip install -r requirements.txt
    python manage.py migrate
    python manage.py import_fuel_prices fuel-prices-for-be-assessment.csv
    python manage.py test routing
    python manage.py runserver

POST http://127.0.0.1:8000/api/v1/route/optimize/

    {"start_location": "New York, NY", "finish_location": "Los Angeles, CA"}

Open `map_url` from the response to see the route and stops.

## Design
- One OSRM call per new route (cached). "City, ST" input is geocoded offline; other text uses Nominatim.
- Stations are placed once, at import time.
- `optimize_fewer_stops` minimises fuel cost plus `STOP_PENALTY` per stop, using the cheapest
  station per 25 miles. The plain greedy `optimize` is checked against brute force and used to test it.

## Assumptions and limits
- The tank starts empty and may end empty, so the total covers all fuel for the trip.
- The first fill is priced at the cheapest station in the first 50 route miles and treated as mile 0.
- Stations sit at their city centre (the CSV has no coordinates), within 10 miles of the route.
  Detour miles are ignored, so real legs can be somewhat longer than computed; lower
  `MAX_RANGE_MILES` for a safety margin.
- Repeated station IDs use the average price. Non-US and unmatched cities are skipped.
- The map cache is in memory: it lasts one hour and resets on restart.
- Public OSRM and Nominatim servers are for light use; self-host for production.
