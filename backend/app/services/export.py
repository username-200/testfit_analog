"""Export helpers: turn a stored calculation result into JSON / GeoJSON / CSV."""
from __future__ import annotations

import csv
import io
import json


def to_json_bytes(result: dict) -> bytes:
    return json.dumps(result, indent=2, ensure_ascii=False).encode("utf-8")


def to_geojson(result: dict) -> dict:
    features = []
    for b in result.get("buildings", []):
        features.append(
            {
                "type": "Feature",
                "geometry": b["footprint"],
                "properties": {
                    "id": b["id"],
                    "name": b.get("name"),
                    "floors_above_ground": b["floors_above_ground"],
                    "height_m": b["height_m"],
                    "footprint_area_m2": b["footprint_area_m2"],
                    "gross_floor_area_m2": b["gross_floor_area_m2"],
                    "usable_area_m2": b.get("usable_area_m2"),
                    "units_count": b.get("units_count"),
                    "parking_spaces": b.get("parking_spaces"),
                },
            }
        )
    site_geom = (result.get("inputs", {}) or {}).get("site", {}).get("boundary")
    if site_geom:
        features.append(
            {
                "type": "Feature",
                "geometry": site_geom,
                "properties": {"role": "site_boundary"},
            }
        )
    return {"type": "FeatureCollection", "features": features}


def to_csv_bytes(result: dict) -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(
        [
            "building_id",
            "name",
            "floors_above_ground",
            "height_m",
            "footprint_area_m2",
            "gross_floor_area_m2",
            "usable_area_m2",
            "efficiency_ratio",
            "units_count",
            "parking_spaces",
        ]
    )
    for b in result.get("buildings", []):
        writer.writerow(
            [
                b["id"],
                b.get("name") or "",
                b["floors_above_ground"],
                b["height_m"],
                b["footprint_area_m2"],
                b["gross_floor_area_m2"],
                b.get("usable_area_m2") if b.get("usable_area_m2") is not None else "",
                b.get("efficiency_ratio") if b.get("efficiency_ratio") is not None else "",
                b.get("units_count") if b.get("units_count") is not None else "",
                b.get("parking_spaces") if b.get("parking_spaces") is not None else "",
            ]
        )
    writer.writerow([])
    indicators = result.get("indicators", {})
    writer.writerow(["indicator", "value"])
    for key, value in indicators.items():
        writer.writerow([key, value if value is not None else ""])
    return buf.getvalue().encode("utf-8")
