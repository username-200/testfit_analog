"""Static reference data for the input forms (spec §1.10).

Building type / structural scheme labels are just a convenience list of
common terms for a dropdown - not a regulated classification. Rule type
metadata comes from app.schemas.rules and carries no numeric defaults.
"""
from __future__ import annotations

from app.schemas.rules import RULE_PARAM_SCHEMA, RuleType

BUILDING_TYPES = [
    "Многоквартирный дом (МКД)",
    "Таунхаусы",
    "Блокированная застройка",
    "Смешанный тип",
]

STRUCTURAL_SCHEMES = [
    "Каркасная",
    "Стеновая (бескаркасная)",
    "Смешанная",
]

UNITS = {
    "area": "m2",
    "length": "m",
    "height": "m",
    "ratio": "0-1",
}


def rule_types_catalog() -> list[dict]:
    return [
        {"type": rt.value, "params": RULE_PARAM_SCHEMA.get(rt, {})}
        for rt in RuleType
    ]
