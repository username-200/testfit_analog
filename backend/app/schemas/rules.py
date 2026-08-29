"""Declarative rule schema.

Rules are user-declared constraints, never invented by the program. Each
rule type below is a transparent, documented check implemented in
app.services.rules_engine — nothing here encodes an actual building code,
SNiP/SanPiN value, or other regulation; all numeric thresholds come from
the user's own input.
"""
from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field


class RuleType(str, Enum):
    min_setback_from_boundary = "min_setback_from_boundary"
    max_height = "max_height"
    max_floors = "max_floors"
    max_building_coverage = "max_building_coverage"
    min_distance_between_buildings = "min_distance_between_buildings"
    min_site_area = "min_site_area"
    parking_ratio = "parking_ratio"
    no_buildings_in_restricted_zones = "no_buildings_in_restricted_zones"
    min_unit_area = "min_unit_area"


class Severity(str, Enum):
    error = "error"
    warning = "warning"


class Rule(BaseModel):
    id: str
    type: RuleType
    enabled: bool = True
    severity: Severity = Severity.error
    params: dict = Field(default_factory=dict)


# Describes, for each rule type, the parameter keys the UI/API expects.
# Purely structural metadata (names + units) - no numeric defaults, since
# those would amount to inventing a norm.
RULE_PARAM_SCHEMA: dict[str, dict[str, str]] = {
    RuleType.min_setback_from_boundary: {"distance_m": "number"},
    RuleType.max_height: {"max_height_m": "number"},
    RuleType.max_floors: {"max_floors": "integer"},
    RuleType.max_building_coverage: {"max_ratio": "number (0-1)"},
    RuleType.min_distance_between_buildings: {"distance_m": "number"},
    RuleType.min_site_area: {"min_area_m2": "number"},
    RuleType.parking_ratio: {"spaces_per_unit": "number"},
    RuleType.no_buildings_in_restricted_zones: {},
    RuleType.min_unit_area: {"min_area_m2": "number"},
}
