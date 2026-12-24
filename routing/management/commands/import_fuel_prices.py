import csv
from collections import defaultdict

from django.core.management.base import BaseCommand
from django.db import transaction

from routing.models import FuelStation
from routing.services.geocoding import city_coords


class Command(BaseCommand):
    help = "Load fuel prices from the CSV and attach city coordinates"

    def add_arguments(self, parser):
        parser.add_argument("path")

    def handle(self, path, **options):
        rows = defaultdict(list)
        with open(path, newline="", encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                rows[int(row["OPIS Truckstop ID"])].append(row)
        stations, skipped = [], 0
        for opis_id, group in rows.items():
            r = group[0]
            city, state = r["City"].strip(), r["State"].strip()
            coords = city_coords(city, state)
            if not coords:
                skipped += 1
                continue
            price = sum(float(g["Retail Price"]) for g in group) / len(group)
            stations.append(FuelStation(
                opis_id=opis_id, name=r["Truckstop Name"].strip(),
                address=r["Address"].strip(), city=city, state=state,
                price=round(price, 4), latitude=coords[0], longitude=coords[1]))
        with transaction.atomic():
            FuelStation.objects.all().delete()
            FuelStation.objects.bulk_create(stations, batch_size=500)
        self.stdout.write(f"Imported {len(stations)} stations, skipped {skipped} without coordinates")
