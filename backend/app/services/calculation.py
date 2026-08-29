"""Server-side calculation engine.

Input -> rules -> generated building footprints -> areas/TEP -> JSON +
formula log, per spec §2.6. All formulas are the plain arithmetic ones
documented in README.md / spec §6; there are no hidden coefficients. When
a value cannot be computed because the user did not supply enough data,
the corresponding output field is left null and a warning explains what
is missing - nothing is guessed.
"""
from __future__ import annotations

import math

from app.services import geometry as geo
from app.services.rules_engine import BuildingGeom, Issue, RuleContext, evaluate_rules


class CalculationError(Exception):
    """A fatal error that prevents any calculation (e.g. invalid site boundary)."""


def _issue_to_dict(issue: Issue) -> dict:
    return {
        "rule_id": issue.rule_id,
        "type": issue.type,
        "severity": issue.severity,
        "message": issue.message,
        "building_id": issue.building_id,
    }


def _build_footprint(shape: dict):
    if shape["type"] == "rectangle":
        return geo.rectangle_footprint(
            width_m=shape["width_m"],
            depth_m=shape["depth_m"],
            position=shape["position"],
            rotation_deg=shape.get("rotation_deg", 0),
        )
    if shape["type"] == "polygon":
        return geo.polygon_footprint(shape["coordinates"])
    raise geo.GeometryError(f"Unsupported shape type '{shape.get('type')}'")


def calculate_scenario(inputs: dict, rules: list[dict]) -> dict:
    errors: list[dict] = []
    warnings: list[dict] = []

    site_input = inputs.get("site") or {}
    try:
        site_poly = geo.polygon_from_geojson(site_input["boundary"])
    except (KeyError, geo.GeometryError) as exc:
        raise CalculationError(f"Site boundary error: {exc}") from exc

    computed_site_area = round(site_poly.area, 4)
    declared_site_area = site_input.get("area_m2")
    if declared_site_area is not None:
        site_area_m2 = declared_site_area
        if abs(declared_site_area - computed_site_area) > max(1.0, computed_site_area * 0.02):
            warnings.append(
                {
                    "rule_id": None,
                    "type": "site_area_mismatch",
                    "severity": "warning",
                    "message": (
                        f"Declared site.area_m2 ({declared_site_area}) differs from the area "
                        f"computed from the boundary polygon ({computed_site_area} m2). "
                        f"The declared value is used for indicators."
                    ),
                    "building_id": None,
                }
            )
    else:
        site_area_m2 = computed_site_area

    restricted_zones = []
    for i, zone in enumerate(inputs.get("situational", {}).get("restricted_zones", []) or []):
        try:
            restricted_zones.append(geo.polygon_from_geojson(zone))
        except geo.GeometryError as exc:
            warnings.append(
                {
                    "rule_id": None,
                    "type": "invalid_restricted_zone",
                    "severity": "warning",
                    "message": f"Restricted zone #{i} could not be parsed and was ignored: {exc}",
                    "building_id": None,
                }
            )

    buildings_out: list[dict] = []
    building_geoms: list[BuildingGeom] = []
    all_units_known = True
    total_units = 0

    for b in inputs.get("buildings", []) or []:
        bid = b.get("id", "?")
        formula_log: list[str] = []
        try:
            footprint = _build_footprint(b["shape"])
        except geo.GeometryError as exc:
            errors.append(
                {
                    "rule_id": None,
                    "type": "geometry_error",
                    "severity": "error",
                    "message": f"Building '{bid}': {exc}",
                    "building_id": bid,
                }
            )
            all_units_known = False
            continue

        footprint_area = round(footprint.area, 4)
        floors = b["floors_above_ground"]
        floor_height = b["floor_height_m"]
        basement_floors = b.get("basement_floors", 0)

        height_m = round(floors * floor_height, 4)
        formula_log.append(f"height_m = floors_above_ground ({floors}) * floor_height_m ({floor_height}) = {height_m}")

        gross_floor_area = round(footprint_area * floors, 4)
        formula_log.append(
            f"gross_floor_area_m2 = footprint_area_m2 ({footprint_area}) * floors_above_ground ({floors}) = {gross_floor_area}"
        )

        efficiency_ratio = b.get("efficiency_ratio")
        # efficiency_ratio and (units_count or avg_unit_area_m2) are required
        # by ScenarioInputs/BuildingInput at save time (see
        # app/schemas/scenario.py), so these branches shouldn't trigger via
        # the normal API - they stay as a safety net for this function's own
        # contract (it also gets called/tested directly with raw dicts).
        usable_area = None
        if efficiency_ratio is not None:
            usable_area = round(gross_floor_area * efficiency_ratio, 4)
            formula_log.append(
                f"usable_area_m2 = gross_floor_area_m2 ({gross_floor_area}) * efficiency_ratio ({efficiency_ratio}) = {usable_area}"
            )
        else:
            warnings.append(
                {
                    "rule_id": None,
                    "type": "missing_data",
                    "severity": "warning",
                    "message": f"Building '{bid}': efficiency_ratio not provided - usable_area_m2 not calculated.",
                    "building_id": bid,
                }
            )

        units_count = b.get("units_count")
        if units_count is None and b.get("avg_unit_area_m2") and usable_area is not None:
            units_count = math.floor(usable_area / b["avg_unit_area_m2"])
            formula_log.append(
                f"units_count = floor(usable_area_m2 ({usable_area}) / avg_unit_area_m2 ({b['avg_unit_area_m2']})) = {units_count}"
            )
        if units_count is None:
            all_units_known = False
            warnings.append(
                {
                    "rule_id": None,
                    "type": "missing_data",
                    "severity": "warning",
                    "message": f"Building '{bid}': units_count not provided and could not be derived "
                    f"(need units_count, or avg_unit_area_m2 with efficiency_ratio) - not calculated.",
                    "building_id": bid,
                }
            )
        else:
            total_units += units_count

        parking_spaces = b.get("parking_spaces")

        buildings_out.append(
            {
                "id": bid,
                "name": b.get("name"),
                "footprint": geo.polygon_to_geojson(footprint),
                "floors_above_ground": floors,
                "basement_floors": basement_floors,
                "height_m": height_m,
                "floor_height_m": floor_height,
                "footprint_area_m2": footprint_area,
                "gross_floor_area_m2": gross_floor_area,
                "usable_area_m2": usable_area,
                "efficiency_ratio": efficiency_ratio,
                "units_count": units_count,
                "parking_spaces": parking_spaces,
                "formula_log": formula_log,
            }
        )
        building_geoms.append(
            BuildingGeom(
                id=bid,
                name=b.get("name"),
                footprint=footprint,
                floors_above_ground=floors,
                height_m=height_m,
                usable_area_m2=usable_area,
                units_count=units_count,
                parking_spaces=parking_spaces,
            )
        )

    total_footprint_area = round(sum(bo["footprint_area_m2"] for bo in buildings_out), 4)
    coverage_ratio = round(total_footprint_area / site_area_m2, 8) if site_area_m2 else 0.0
    total_gross_floor_area = round(sum(bo["gross_floor_area_m2"] for bo in buildings_out), 4)

    usable_values = [bo["usable_area_m2"] for bo in buildings_out if bo["usable_area_m2"] is not None]
    total_usable_area = round(sum(usable_values), 4) if usable_values else None
    if usable_values and len(usable_values) < len(buildings_out):
        warnings.append(
            {
                "rule_id": None,
                "type": "partial_data",
                "severity": "warning",
                "message": f"total_usable_area_m2 sums only {len(usable_values)} of {len(buildings_out)} "
                f"buildings; the rest are missing efficiency_ratio.",
                "building_id": None,
            }
        )

    total_units_out = total_units if all_units_known and buildings_out else (total_units if total_units else None)
    if not all_units_known and total_units:
        warnings.append(
            {
                "rule_id": None,
                "type": "partial_data",
                "severity": "warning",
                "message": "total_units sums only the buildings with a known unit count.",
                "building_id": None,
            }
        )
    if not buildings_out:
        total_units_out = None

    parking_values = [bo["parking_spaces"] for bo in buildings_out if bo["parking_spaces"] is not None]
    total_parking = sum(parking_values) if parking_values else None

    ctx = RuleContext(
        site=site_poly,
        site_area_m2=site_area_m2,
        buildings=building_geoms,
        restricted_zones=restricted_zones,
        total_units=total_units_out,
    )
    rule_issues = evaluate_rules(rules, ctx)
    for issue in rule_issues:
        target = errors if issue.severity == "error" else warnings
        target.append(_issue_to_dict(issue))

    applied_rules = [
        {"id": r.get("id"), "type": r.get("type"), "severity": r.get("severity"), "enabled": r.get("enabled", True)}
        for r in rules
    ]

    return {
        "inputs": inputs,
        "applied_rules": applied_rules,
        "buildings": buildings_out,
        "indicators": {
            "site_area_m2": site_area_m2,
            "total_footprint_area_m2": total_footprint_area,
            "building_coverage_ratio": coverage_ratio,
            "total_gross_floor_area_m2": total_gross_floor_area,
            "total_usable_area_m2": total_usable_area,
            "total_units": total_units_out,
            "total_parking_spaces": total_parking,
            "buildings_count": len(buildings_out),
        },
        "warnings": warnings,
        "errors": errors,
    }
