from __future__ import annotations

import datetime as dt
import uuid

from sqlalchemy import JSON, DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


def _uuid() -> str:
    return str(uuid.uuid4())


class Scenario(Base):
    """A single build-out scenario for a project.

    `inputs` holds the raw user-supplied parameters (site, geometry,
    technical, situational, buildings) and `rules` holds the declarative
    rule set applied to it. Both are stored as JSON blobs: this is an MVP
    and the shape is documented in README.md / the API response models
    rather than normalized into many tables.
    """

    __tablename__ = "scenarios"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.id"), nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    parent_scenario_id: Mapped[str | None] = mapped_column(
        ForeignKey("scenarios.id"), nullable=True
    )
    created_by: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False)

    inputs: Mapped[dict] = mapped_column(JSON, default=dict)
    rules: Mapped[list] = mapped_column(JSON, default=list)

    created_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: dt.datetime.now(dt.timezone.utc)
    )
    updated_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: dt.datetime.now(dt.timezone.utc),
        onupdate=lambda: dt.datetime.now(dt.timezone.utc),
    )

    project: Mapped["Project"] = relationship(back_populates="scenarios")
    revisions: Mapped[list["ScenarioRevision"]] = relationship(
        back_populates="scenario", cascade="all, delete-orphan", order_by="ScenarioRevision.created_at"
    )
    results: Mapped[list["CalculationResult"]] = relationship(
        back_populates="scenario", cascade="all, delete-orphan", order_by="CalculationResult.created_at"
    )


class ScenarioRevision(Base):
    """Append-only audit trail of scenario input/rule changes."""

    __tablename__ = "scenario_revisions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    scenario_id: Mapped[str] = mapped_column(ForeignKey("scenarios.id"), nullable=False)
    changed_by: Mapped[str] = mapped_column(ForeignKey("users.id"), nullable=False)
    snapshot: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[dt.datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: dt.datetime.now(dt.timezone.utc)
    )

    scenario: Mapped["Scenario"] = relationship(back_populates="revisions")
