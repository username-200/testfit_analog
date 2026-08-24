from __future__ import annotations

from fastapi import APIRouter

from app.reference.catalog import BUILDING_TYPES, STRUCTURAL_SCHEMES, UNITS, rule_types_catalog

router = APIRouter(prefix="/reference", tags=["reference"])


@router.get("/building-types")
def building_types() -> list[str]:
    return BUILDING_TYPES


@router.get("/structural-schemes")
def structural_schemes() -> list[str]:
    return STRUCTURAL_SCHEMES


@router.get("/units")
def units() -> dict:
    return UNITS


@router.get("/rule-types")
def rule_types() -> list[dict]:
    return rule_types_catalog()
