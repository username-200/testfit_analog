from __future__ import annotations

import datetime as dt
import uuid

from sqlalchemy import JSON, DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


def _uuid() -> str:
    return str(uuid.uuid4())


class CalculationResult(Base):
    """Stored output of a scenario calculation run (see app.services.calculation).

    `result_json` follows the structure documented in README.md /
    schemas.result.CalculationResultOut (project_id, scenario_id, inputs,
    buildings, indicators, warnings, errors, timestamp).
    """

    __tablename__ = "calculation_results"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    scenario_id: Mapped[str] = mapped_column(ForeignKey("scenarios.id"), nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="done")  # queued/running/done/error
    result_json: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: dt.datetime.now(dt.timezone.utc)
    )

    scenario: Mapped["Scenario"] = relationship(back_populates="results")
