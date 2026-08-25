"""Scenario input schema.

Coordinates are local, planar, and in meters (a "локальная СК" per the
spec) - not geographic lon/lat. This keeps area/distance math exact with
plain planar geometry (Shapely) and avoids pulling in a projection
library or depending on a map-tile service. See README.md for the
rationale. GeoJSON-shaped structures below reuse the standard
Polygon/coordinates layout but store [x_m, y_m] pairs in that local frame.
"""
from __future__ import annotations

import datetime as dt
from typing import Annotated, Literal, Union

from pydantic import BaseModel, Field, field_validator, model_validator

from app.schemas.rules import Rule


class Polygon(BaseModel):
    type: str = "Polygon"
    # list of linear rings; first ring is the exterior boundary
    coordinates: list[list[list[float]]]

    @field_validator("coordinates")
    @classmethod
    def _non_empty(cls, v: list[list[list[float]]]) -> list[list[list[float]]]:
        if not v or len(v[0]) < 3:
            raise ValueError("Polygon must have an exterior ring with at least 3 points")
        return v


class SiteInput(BaseModel):
    boundary: Polygon
    area_m2: float | None = Field(default=None, gt=0)
    coordinate_system: str = "local"
    # Purely a user-entered reference for looking the parcel up on the
    # public Rosreestr cadastral map (pkk.rosreestr.ru) - never fetched,
    # parsed, or validated against any registry. It does not feed the
    # boundary/geometry used in calculations; the user still draws/enters
    # that themselves. See README "Cadastral map reference".
    cadastral_number: str | None = Field(default=None, max_length=64)


class GeometryInput(BaseModel):
    max_height_m: float | None = Field(default=None, gt=0)
    max_floors: int | None = Field(default=None, gt=0)
    setback_m: float | None = Field(default=None, ge=0)
    orientation_deg: float | None = None


class ParkingInput(BaseModel):
    spaces: int | None = Field(default=None, ge=0)
    area_m2: float | None = Field(default=None, ge=0)


class TechnicalInput(BaseModel):
    building_type: str | None = None
    structural_scheme: str | None = None
    parking: ParkingInput = Field(default_factory=ParkingInput)
    notes: str | None = None


class SituationalInput(BaseModel):
    restricted_zones: list[Polygon] = Field(default_factory=list)
    neighboring_buildings: list[Polygon] = Field(default_factory=list)
    existing_roads: list[dict] = Field(default_factory=list)
    orientation_note: str | None = None
    wind_note: str | None = None
    noise_note: str | None = None
    notes: str | None = None


class RectangleShape(BaseModel):
    type: Literal["rectangle"] = "rectangle"
    width_m: float = Field(gt=0)
    depth_m: float = Field(gt=0)
    position: list[float] = Field(description="[x, y] of the rectangle centroid, meters")
    rotation_deg: float = 0


class PolygonShape(BaseModel):
    type: Literal["polygon"] = "polygon"
    coordinates: list[list[float]] = Field(description="[[x, y], ...] closed or open ring, meters")


BuildingShape = Annotated[Union[RectangleShape, PolygonShape], Field(discriminator="type")]


class BuildingInput(BaseModel):
    """A building's required fields are exactly the ones the calculation
    engine needs to produce every ТЭП value without guessing anything
    (spec constraint: never silently default a missing number). Anything
    not required here (e.g. parking_spaces) is allowed to stay unset, and
    the corresponding output is simply left null with a warning - see
    app/services/calculation.py.
    """

    id: str
    name: str | None = None
    shape: BuildingShape
    floors_above_ground: int = Field(gt=0)
    floor_height_m: float = Field(gt=0)
    basement_floors: int = Field(default=0, ge=0)
    efficiency_ratio: float = Field(gt=0, le=1, description="Required - needed for usable_area_m2.")
    units_count: int | None = Field(default=None, ge=0)
    avg_unit_area_m2: float | None = Field(default=None, gt=0)
    parking_spaces: int | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def _require_unit_sizing(self) -> "BuildingInput":
        if self.units_count is None and self.avg_unit_area_m2 is None:
            raise ValueError(
                f"Building '{self.id}': specify either units_count or avg_unit_area_m2 "
                "so units_count can be determined - otherwise total_units/parking "
                "requirements can never be calculated."
            )
        return self


class ScenarioInputs(BaseModel):
    site: SiteInput
    geometry: GeometryInput = Field(default_factory=GeometryInput)
    technical: TechnicalInput = Field(default_factory=TechnicalInput)
    situational: SituationalInput = Field(default_factory=SituationalInput)
    buildings: list[BuildingInput] = Field(default_factory=list)


class ScenarioCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    inputs: ScenarioInputs
    rules: list[Rule] = Field(default_factory=list)
    parent_scenario_id: str | None = None


class ScenarioUpdate(BaseModel):
    name: str | None = None
    inputs: ScenarioInputs | None = None
    rules: list[Rule] | None = None


class ScenarioOut(BaseModel):
    id: str
    project_id: str
    name: str
    parent_scenario_id: str | None
    created_by: str
    inputs: dict
    rules: list
    created_at: dt.datetime
    updated_at: dt.datetime

    model_config = {"from_attributes": True}
