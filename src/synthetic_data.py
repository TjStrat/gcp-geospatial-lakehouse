"""
Deterministic synthetic data generator for Outdoor Wildlife, Habitat & Public-Access Telemetry.

Produces 100% fictional wildlife observation records (Western US public lands),
including realistic geospatial geometries, sensitive-species flags, and synthetic
observer PII so ETL pipelines, masking rules, and Dataplex quality checks can be
tested locally with zero proprietary data or external API dependencies.
"""

from datetime import date, timedelta
import hashlib
import math
import random
from typing import Any


SYNTHETIC_SPECIES = [
    ("Mule Deer", "Odocoileus hemionus", "Mammals", "Big Game", False),
    ("Rocky Mountain Elk", "Cervus canadensis", "Mammals", "Big Game", False),
    ("Cutthroat Trout", "Oncorhynchus clarkii", "Aquatics", "Coldwater Fish", False),
    ("Greater Sage-Grouse", "Centrocercus urophasianus", "Birds", "Sensitive Upland", True),
    ("Pygmy Rabbit", "Brachylagus idahoensis", "Mammals", "Sensitive Small Mammal", True),
    ("Golden Eagle", "Aquila chrysaetos", "Birds", "Sensitive Raptor", True),
]

PUBLIC_LAND_UNITS = [
    "Wasatch-Cache National Forest",
    "Sawtooth National Forest",
    "Bridger-Teton National Forest",
    "Red Canyon BLM District",
    "High Uintas Wilderness",
]

SYNTHETIC_OBSERVERS = [
    ("Jordan Rivera", "j.rivera@example.org"),
    ("Casey Morgan", "c.morgan@example.org"),
    ("Taylor Brooks", "t.brooks@example.org"),
    ("Avery Chen", "a.chen@example.org"),
]


def mask_coordinates(record_uuid: str, x: float, y: float, max_miles: float = 0.5) -> tuple[float, float]:
    """
    Apply a deterministic, cos(Y)-scaled radial offset within <= max_miles.

    Seeding from `record_uuid` ensures MaskedX and MaskedY stay locked across
    repeated ETL runs (preventing triangulation of sensitive species across refreshes).
    """
    digest = hashlib.sha256(record_uuid.encode("utf-8")).digest()
    # Deterministic angle in [0, 2*pi) and radius in [0.15 * max_miles, max_miles]
    angle_frac = int.from_bytes(digest[:4], "big") / (2**32)
    radius_frac = int.from_bytes(digest[4:8], "big") / (2**32)

    theta = angle_frac * 2.0 * math.pi
    radius_miles = (0.15 + 0.85 * math.sqrt(radius_frac)) * max_miles

    deg_lat = (radius_miles / 69.0) * math.sin(theta)
    cos_lat = max(math.cos(math.radians(y)), 0.1)
    deg_lon = (radius_miles / (69.0 * cos_lat)) * math.cos(theta)

    return round(x + deg_lon, 6), round(y + deg_lat, 6)


def generate_synthetic_observations(count: int = 25, seed: int = 42) -> list[dict[str, Any]]:
    """Generate deterministic raw observation records mimicking a spatial API export."""
    rng = random.Random(seed)
    start_date = date(2023, 4, 1)
    records: list[dict[str, Any]] = []

    for i in range(count):
        species_name, sci_name, group, category, is_sensitive = rng.choice(SYNTHETIC_SPECIES)
        obs_date = start_date + timedelta(days=rng.randint(0, 900))
        observer_name, observer_email = rng.choice(SYNTHETIC_OBSERVERS)

        # Synthetic Western US bounding box (lon: -114.0 to -109.0, lat: 37.5 to 42.0)
        x = round(rng.uniform(-114.0, -109.0), 6)
        y = round(rng.uniform(37.5, 42.0), 6)
        record_uuid = hashlib.md5(f"synthetic-obs-{seed}-{i}".encode("utf-8")).hexdigest()

        records.append(
            {
                "RecordUUID": record_uuid,
                "ObservationDate": obs_date.isoformat(),
                "SpeciesName": species_name,
                "ScientificName": sci_name,
                "SpeciesGroup": group,
                "SpeciesCategory": category,
                "DetectionStatus": rng.choice(["Presence", "Presence", "Presence", "Absence"]),
                "IsSensitiveSpecies": is_sensitive,
                "PublicLandUnit": rng.choice(PUBLIC_LAND_UNITS),
                "ObserverName": observer_name,
                "ObserverEmail": observer_email,
                "SHAPE": {"x": x, "y": y},
                # Include a realistic Esri-style system column to exercise clean_columns()
                "SHAPE.STLength()": 0.0,
            }
        )

    return records


if __name__ == "__main__":
    sample = generate_synthetic_observations(count=3)
    for row in sample:
        mx, my = mask_coordinates(row["RecordUUID"], row["SHAPE"]["x"], row["SHAPE"]["y"])
        print(
            f"{row['ObservationDate']} | {row['SpeciesName']} ({row['ScientificName']}) | "
            f"Sensitive={row['IsSensitiveSpecies']} | Exact=({row['SHAPE']['x']}, {row['SHAPE']['y']}) -> "
            f"Masked=({mx}, {my})"
        )
