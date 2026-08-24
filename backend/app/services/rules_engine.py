"""Rule evaluation engine.

Every check below is a plain, transparent comparison against a
user-supplied parameter (see app.schemas.rules). Nothing here encodes an
actual building code, SNiP/SanPiN value, or other regulation - if a rule
is not present in a scenario's rule set, the corresponding aspect is
simply not checked, and no default is substituted.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from shapely.geometry import Polygon as ShapelyPolygon

from app.services import geometry as geo


@dataclass
class BuildingGeom:
    id: str
    name: str | None
    footprint: ShapelyPolygon
    floors_above_ground: int
    height_m: float
    usable_area_m2: float | None
    units_count: int | None
    parking_spaces: int | None


@dataclass
class Issue:
    type: str
    severity: str
    message: str
    rule_id: str | None = None
    building_id: str | None = None


@dataclass
class RuleContext:
    site: ShapelyPolygon
    site_area_m2: float
    buildings: list[BuildingGeom]
    restricted_zones: list[ShapelyPolygon] = field(default_factory=list)
    total_units: int | None = None


def evaluate_rules(rules: list[dict], ctx: RuleContext) -> list[Issue]:
    issues: list[Issue] = []
    for rule in rules:
        if not rule.get("enabled", True):
            continue
        rtype = rule.get("type")
        severity = rule.get("severity", "error")
        params = rule.get("params", {}) or {}
        rule_id = rule.get("id")
        handler = _HANDLERS.get(rtype)
        if handler is None:
            issues.append(
                Issue(
                    type="unknown_rule_type",
                    severity="warning",
                    message=f"Unknown rule type '{rtype}' - skipped.",
                    rule_id=rule_id,
                )
            )
            continue
        issues.extend(handler(rule_id, severity, params, ctx))
    return issues


def _min_setback_from_boundary(rule_id, severity, params, ctx: RuleContext) -> list[Issue]:
    distance_m = params.get("distance_m")
    if distance_m is None:
        return [Issue("min_setback_from_boundary", "warning", "Rule missing 'distance_m' param - skipped.", rule_id)]
    out = []
    for b in ctx.buildings:
        actual = geo.min_distance_to_boundary(b.footprint, ctx.site)
        if not ctx.site.contains(b.footprint):
            out.append(
                Issue(
                    "min_setback_from_boundary", severity,
                    f"Building '{b.id}' extends outside the site boundary.",
                    rule_id, b.id,
                )
            )
        elif actual < distance_m:
            out.append(
                Issue(
                    "min_setback_from_boundary", severity,
                    f"Building '{b.id}' is {actual:.2f} m from the site boundary, "
                    f"less than the required {distance_m} m.",
                    rule_id, b.id,
                )
            )
    return out


def _max_height(rule_id, severity, params, ctx: RuleContext) -> list[Issue]:
    max_h = params.get("max_height_m")
    if max_h is None:
        return [Issue("max_height", "warning", "Rule missing 'max_height_m' param - skipped.", rule_id)]
    out = []
    for b in ctx.buildings:
        if b.height_m > max_h:
            out.append(
                Issue(
                    "max_height", severity,
                    f"Building '{b.id}' height {b.height_m:.2f} m exceeds max {max_h} m.",
                    rule_id, b.id,
                )
            )
    return out


def _max_floors(rule_id, severity, params, ctx: RuleContext) -> list[Issue]:
    max_floors = params.get("max_floors")
    if max_floors is None:
        return [Issue("max_floors", "warning", "Rule missing 'max_floors' param - skipped.", rule_id)]
    out = []
    for b in ctx.buildings:
        if b.floors_above_ground > max_floors:
            out.append(
                Issue(
                    "max_floors", severity,
                    f"Building '{b.id}' has {b.floors_above_ground} floors, exceeding max {max_floors}.",
                    rule_id, b.id,
                )
            )
    return out


def _max_building_coverage(rule_id, severity, params, ctx: RuleContext) -> list[Issue]:
    max_ratio = params.get("max_ratio")
    if max_ratio is None:
        return [Issue("max_building_coverage", "warning", "Rule missing 'max_ratio' param - skipped.", rule_id)]
    total_footprint = sum(b.footprint.area for b in ctx.buildings)
    ratio = total_footprint / ctx.site_area_m2 if ctx.site_area_m2 else 0
    if ratio > max_ratio:
        return [
            Issue(
                "max_building_coverage", severity,
                f"Building coverage ratio {ratio:.3f} exceeds max {max_ratio}.",
                rule_id,
            )
        ]
    return []


def _min_distance_between_buildings(rule_id, severity, params, ctx: RuleContext) -> list[Issue]:
    distance_m = params.get("distance_m")
    if distance_m is None:
        return [Issue("min_distance_between_buildings", "warning", "Rule missing 'distance_m' param - skipped.", rule_id)]
    out = []
    buildings = ctx.buildings
    for i in range(len(buildings)):
        for j in range(i + 1, len(buildings)):
            a, b = buildings[i], buildings[j]
            actual = a.footprint.distance(b.footprint)
            if actual < distance_m:
                out.append(
                    Issue(
                        "min_distance_between_buildings", severity,
                        f"Buildings '{a.id}' and '{b.id}' are {actual:.2f} m apart, "
                        f"less than the required {distance_m} m.",
                        rule_id, a.id,
                    )
                )
    return out


def _min_site_area(rule_id, severity, params, ctx: RuleContext) -> list[Issue]:
    min_area = params.get("min_area_m2")
    if min_area is None:
        return [Issue("min_site_area", "warning", "Rule missing 'min_area_m2' param - skipped.", rule_id)]
    if ctx.site_area_m2 < min_area:
        return [
            Issue(
                "min_site_area", severity,
                f"Site area {ctx.site_area_m2:.2f} m2 is below the required minimum {min_area} m2.",
                rule_id,
            )
        ]
    return []


def _parking_ratio(rule_id, severity, params, ctx: RuleContext) -> list[Issue]:
    spaces_per_unit = params.get("spaces_per_unit")
    if spaces_per_unit is None:
        return [Issue("parking_ratio", "warning", "Rule missing 'spaces_per_unit' param - skipped.", rule_id)]
    if ctx.total_units is None:
        return [Issue("parking_ratio", "warning", "Cannot evaluate parking_ratio: total units unknown.", rule_id)]
    required = math.ceil(ctx.total_units * spaces_per_unit)
    provided = sum(b.parking_spaces or 0 for b in ctx.buildings)
    if provided < required:
        return [
            Issue(
                "parking_ratio", severity,
                f"Provided {provided} parking spaces, below the required {required} "
                f"({ctx.total_units} units x {spaces_per_unit}).",
                rule_id,
            )
        ]
    return []


def _no_buildings_in_restricted_zones(rule_id, severity, params, ctx: RuleContext) -> list[Issue]:
    if not ctx.restricted_zones:
        return []
    out = []
    for b in ctx.buildings:
        for zone in ctx.restricted_zones:
            if b.footprint.intersects(zone):
                out.append(
                    Issue(
                        "no_buildings_in_restricted_zones", severity,
                        f"Building '{b.id}' intersects a restricted zone.",
                        rule_id, b.id,
                    )
                )
                break
    return out


def _min_unit_area(rule_id, severity, params, ctx: RuleContext) -> list[Issue]:
    min_area = params.get("min_area_m2")
    if min_area is None:
        return [Issue("min_unit_area", "warning", "Rule missing 'min_area_m2' param - skipped.", rule_id)]
    out = []
    for b in ctx.buildings:
        if not b.units_count or not b.usable_area_m2:
            continue
        avg_area = b.usable_area_m2 / b.units_count
        if avg_area < min_area:
            out.append(
                Issue(
                    "min_unit_area", severity,
                    f"Building '{b.id}' average unit area {avg_area:.2f} m2 is below "
                    f"the required minimum {min_area} m2.",
                    rule_id, b.id,
                )
            )
    return out


_HANDLERS = {
    "min_setback_from_boundary": _min_setback_from_boundary,
    "max_height": _max_height,
    "max_floors": _max_floors,
    "max_building_coverage": _max_building_coverage,
    "min_distance_between_buildings": _min_distance_between_buildings,
    "min_site_area": _min_site_area,
    "parking_ratio": _parking_ratio,
    "no_buildings_in_restricted_zones": _no_buildings_in_restricted_zones,
    "min_unit_area": _min_unit_area,
}
