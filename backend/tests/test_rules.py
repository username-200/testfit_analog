from __future__ import annotations

from app.services import geometry as geo
from app.services.rules_engine import BuildingGeom, RuleContext, evaluate_rules

SITE = geo.polygon_from_geojson(
    {"type": "Polygon", "coordinates": [[[0, 0], [100, 0], [100, 100], [0, 100], [0, 0]]]}
)


def _ctx(buildings, **kwargs):
    return RuleContext(site=SITE, site_area_m2=SITE.area, buildings=buildings, **kwargs)


def test_max_height_violation():
    b = BuildingGeom("b1", None, geo.rectangle_footprint(10, 10, [50, 50], 0), 10, 30, None, None, None)
    rules = [{"id": "r1", "type": "max_height", "enabled": True, "severity": "error", "params": {"max_height_m": 20}}]
    issues = evaluate_rules(rules, _ctx([b]))
    assert len(issues) == 1
    assert issues[0].severity == "error"
    assert "30" in issues[0].message


def test_max_height_ok():
    b = BuildingGeom("b1", None, geo.rectangle_footprint(10, 10, [50, 50], 0), 5, 15, None, None, None)
    rules = [{"id": "r1", "type": "max_height", "enabled": True, "severity": "error", "params": {"max_height_m": 20}}]
    assert evaluate_rules(rules, _ctx([b])) == []


def test_disabled_rule_skipped():
    b = BuildingGeom("b1", None, geo.rectangle_footprint(10, 10, [50, 50], 0), 10, 30, None, None, None)
    rules = [{"id": "r1", "type": "max_height", "enabled": False, "severity": "error", "params": {"max_height_m": 20}}]
    assert evaluate_rules(rules, _ctx([b])) == []


def test_min_setback_from_boundary_violation():
    b = BuildingGeom("b1", None, geo.rectangle_footprint(10, 10, [3, 50], 0), 5, 15, None, None, None)
    rules = [
        {
            "id": "r1",
            "type": "min_setback_from_boundary",
            "enabled": True,
            "severity": "error",
            "params": {"distance_m": 5},
        }
    ]
    issues = evaluate_rules(rules, _ctx([b]))
    assert len(issues) == 1


def test_min_setback_building_outside_site():
    b = BuildingGeom("b1", None, geo.rectangle_footprint(10, 10, [150, 150], 0), 5, 15, None, None, None)
    rules = [
        {"id": "r1", "type": "min_setback_from_boundary", "enabled": True, "severity": "error", "params": {"distance_m": 5}}
    ]
    issues = evaluate_rules(rules, _ctx([b]))
    assert any("outside" in i.message for i in issues)


def test_max_building_coverage():
    b = BuildingGeom("b1", None, geo.rectangle_footprint(50, 50, [50, 50], 0), 1, 3, None, None, None)
    rules = [
        {"id": "r1", "type": "max_building_coverage", "enabled": True, "severity": "warning", "params": {"max_ratio": 0.2}}
    ]
    issues = evaluate_rules(rules, _ctx([b]))
    assert len(issues) == 1
    assert issues[0].severity == "warning"


def test_min_distance_between_buildings():
    b1 = BuildingGeom("b1", None, geo.rectangle_footprint(10, 10, [20, 50], 0), 1, 3, None, None, None)
    b2 = BuildingGeom("b2", None, geo.rectangle_footprint(10, 10, [28, 50], 0), 1, 3, None, None, None)
    rules = [
        {
            "id": "r1",
            "type": "min_distance_between_buildings",
            "enabled": True,
            "severity": "error",
            "params": {"distance_m": 10},
        }
    ]
    issues = evaluate_rules(rules, _ctx([b1, b2]))
    assert len(issues) == 1


def test_parking_ratio_insufficient():
    b = BuildingGeom("b1", None, geo.rectangle_footprint(10, 10, [50, 50], 0), 5, 15, 500, 20, 5)
    rules = [
        {"id": "r1", "type": "parking_ratio", "enabled": True, "severity": "error", "params": {"spaces_per_unit": 1}}
    ]
    issues = evaluate_rules(rules, _ctx([b], total_units=20))
    assert len(issues) == 1
    assert "20" in issues[0].message


def test_min_unit_area_violation():
    b = BuildingGeom("b1", None, geo.rectangle_footprint(10, 10, [50, 50], 0), 5, 15, 100, 5, None)
    rules = [
        {"id": "r1", "type": "min_unit_area", "enabled": True, "severity": "warning", "params": {"min_area_m2": 30}}
    ]
    issues = evaluate_rules(rules, _ctx([b]))
    assert len(issues) == 1


def test_no_buildings_in_restricted_zones():
    zone = geo.rectangle_footprint(20, 20, [50, 50], 0)
    b = BuildingGeom("b1", None, geo.rectangle_footprint(10, 10, [50, 50], 0), 5, 15, None, None, None)
    rules = [{"id": "r1", "type": "no_buildings_in_restricted_zones", "enabled": True, "severity": "error", "params": {}}]
    issues = evaluate_rules(rules, _ctx([b], restricted_zones=[zone]))
    assert len(issues) == 1


def test_unknown_rule_type_produces_warning():
    rules = [{"id": "r1", "type": "made_up_rule", "enabled": True, "severity": "error", "params": {}}]
    issues = evaluate_rules(rules, _ctx([]))
    assert len(issues) == 1
    assert issues[0].severity == "warning"
    assert issues[0].type == "unknown_rule_type"
