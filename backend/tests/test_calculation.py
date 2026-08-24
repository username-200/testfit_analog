from __future__ import annotations

import pytest

from app.services.calculation import CalculationError, calculate_scenario


def _base_inputs(**overrides):
    inputs = {
        "site": {
            "boundary": {
                "type": "Polygon",
                "coordinates": [[[0, 0], [120, 0], [120, 100], [0, 100], [0, 0]]],
            }
        },
        "geometry": {},
        "technical": {},
        "situational": {"restricted_zones": []},
        "buildings": [
            {
                "id": "building-1",
                "shape": {"type": "rectangle", "width_m": 40, "depth_m": 20, "position": [60, 50], "rotation_deg": 0},
                "floors_above_ground": 9,
                "floor_height_m": 3.2,
                "efficiency_ratio": 0.8,
                "units_count": 72,
                "parking_spaces": 36,
            }
        ],
    }
    inputs.update(overrides)
    return inputs


def test_calculate_matches_spec_example_formulas():
    result = calculate_scenario(_base_inputs(), rules=[])
    b = result["buildings"][0]
    assert b["footprint_area_m2"] == pytest.approx(800.0)
    assert b["gross_floor_area_m2"] == pytest.approx(7200.0)
    assert b["usable_area_m2"] == pytest.approx(5760.0)
    assert b["height_m"] == pytest.approx(28.8)

    ind = result["indicators"]
    assert ind["site_area_m2"] == pytest.approx(12000.0)
    assert ind["total_gross_floor_area_m2"] == pytest.approx(7200.0)
    assert ind["total_usable_area_m2"] == pytest.approx(5760.0)
    assert ind["total_units"] == 72
    assert ind["total_parking_spaces"] == 36
    assert ind["building_coverage_ratio"] == pytest.approx(800 / 12000)
    assert result["errors"] == []


def test_invalid_site_boundary_raises_calculation_error():
    inputs = _base_inputs()
    inputs["site"]["boundary"] = {"type": "Polygon", "coordinates": [[[0, 0], [1, 1]]]}
    with pytest.raises(CalculationError):
        calculate_scenario(inputs, rules=[])


def test_missing_efficiency_ratio_produces_warning_not_guess():
    inputs = _base_inputs()
    del inputs["buildings"][0]["efficiency_ratio"]
    result = calculate_scenario(inputs, rules=[])
    b = result["buildings"][0]
    assert b["usable_area_m2"] is None
    assert any(w["type"] == "missing_data" for w in result["warnings"])


def test_units_count_derived_from_avg_unit_area():
    inputs = _base_inputs()
    del inputs["buildings"][0]["units_count"]
    inputs["buildings"][0]["avg_unit_area_m2"] = 80
    result = calculate_scenario(inputs, rules=[])
    b = result["buildings"][0]
    # usable_area_m2 = 5760 -> 5760 / 80 = 72
    assert b["units_count"] == 72


def test_building_geometry_error_recorded_not_fatal():
    inputs = _base_inputs()
    inputs["buildings"][0]["shape"] = {"type": "polygon", "coordinates": [[0, 0], [1, 1]]}
    result = calculate_scenario(inputs, rules=[])
    assert result["buildings"] == []
    assert any(e["type"] == "geometry_error" for e in result["errors"])


def test_rule_violation_flows_into_errors():
    inputs = _base_inputs()
    rules = [
        {"id": "r1", "type": "max_height", "enabled": True, "severity": "error", "params": {"max_height_m": 10}}
    ]
    result = calculate_scenario(inputs, rules)
    assert any(e["type"] == "max_height" for e in result["errors"])


def test_site_area_mismatch_warns_but_uses_declared_value():
    inputs = _base_inputs()
    inputs["site"]["area_m2"] = 5000  # far off from the 12000 computed from the boundary
    result = calculate_scenario(inputs, rules=[])
    assert result["indicators"]["site_area_m2"] == 5000
    assert any(w["type"] == "site_area_mismatch" for w in result["warnings"])


def test_polygon_shape_building_l_shape():
    inputs = _base_inputs()
    inputs["buildings"][0]["shape"] = {
        "type": "polygon",
        "coordinates": [[10, 10], [50, 10], [50, 30], [30, 30], [30, 50], [10, 50]],
    }
    result = calculate_scenario(inputs, rules=[])
    assert result["errors"] == []
    b = result["buildings"][0]
    # L-shape footprint area = 40*20 + 20*20 = 1200
    assert b["footprint_area_m2"] == pytest.approx(1200.0)


def test_no_buildings_still_returns_indicators():
    inputs = _base_inputs()
    inputs["buildings"] = []
    result = calculate_scenario(inputs, rules=[])
    assert result["indicators"]["total_units"] is None
    assert result["indicators"]["buildings_count"] == 0
