"""Output schema for a calculation run, matching the structure in the
spec's section 4 (project_id, scenario_id, inputs, buildings, indicators,
warnings, errors, timestamp). All values carry their unit in the field
name; nothing here is a substitute for the record kept in
app.services.calculation's formula log.
"""
from __future__ import annotations

from pydantic import BaseModel


class Issue(BaseModel):
    rule_id: str | None = None
    type: str
    severity: str  # error | warning
    message: str
    building_id: str | None = None


class BuildingResult(BaseModel):
    id: str
    name: str | None = None
    footprint: dict  # GeoJSON-shaped Polygon in local meters
    floors_above_ground: int
    basement_floors: int
    height_m: float
    floor_height_m: float
    footprint_area_m2: float
    gross_floor_area_m2: float
    usable_area_m2: float | None
    efficiency_ratio: float | None
    units_count: int | None
    parking_spaces: int | None
    formula_log: list[str]


class Indicators(BaseModel):
    site_area_m2: float
    total_footprint_area_m2: float
    building_coverage_ratio: float
    total_gross_floor_area_m2: float
    total_usable_area_m2: float | None
    total_units: int | None
    total_parking_spaces: int | None
    buildings_count: int


class CalculationResultOut(BaseModel):
    id: str
    project_id: str
    scenario_id: str
    created_at: str
    status: str
    inputs: dict
    applied_rules: list
    buildings: list[BuildingResult]
    indicators: Indicators
    warnings: list[Issue]
    errors: list[Issue]
