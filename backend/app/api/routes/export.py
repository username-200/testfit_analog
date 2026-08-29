from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import JSONResponse, Response
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_project_role
from app.db.session import get_db
from app.models.calculation import CalculationResult
from app.models.project import Project
from app.models.scenario import Scenario
from app.models.user import User
from app.services import export as export_service

router = APIRouter(prefix="/scenarios", tags=["export"])


def _latest_result(scenario_id: str, db: Session) -> tuple[Scenario, dict]:
    scenario = db.get(Scenario, scenario_id)
    if scenario is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Scenario not found")
    project = db.get(Project, scenario.project_id)
    return scenario, project


def _get_result_or_404(scenario_id: str, db: Session) -> CalculationResult:
    record = (
        db.query(CalculationResult)
        .filter(CalculationResult.scenario_id == scenario_id)
        .order_by(CalculationResult.created_at.desc())
        .first()
    )
    if record is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No calculation result to export yet")
    return record


@router.get("/{scenario_id}/export/json")
def export_json(scenario_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    scenario, project = _latest_result(scenario_id, db)
    require_project_role(project, user, db, "viewer")
    record = _get_result_or_404(scenario_id, db)
    payload = {"id": record.id, "scenario_id": scenario_id, "created_at": record.created_at.isoformat(), **record.result_json}
    return Response(
        content=export_service.to_json_bytes(payload),
        media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="scenario-{scenario_id}.json"'},
    )


@router.get("/{scenario_id}/export/geojson")
def export_geojson(scenario_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    scenario, project = _latest_result(scenario_id, db)
    require_project_role(project, user, db, "viewer")
    record = _get_result_or_404(scenario_id, db)
    geojson = export_service.to_geojson(record.result_json)
    return JSONResponse(
        content=geojson,
        headers={"Content-Disposition": f'attachment; filename="scenario-{scenario_id}.geojson"'},
    )


@router.get("/{scenario_id}/export/csv")
def export_csv(scenario_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    scenario, project = _latest_result(scenario_id, db)
    require_project_role(project, user, db, "viewer")
    record = _get_result_or_404(scenario_id, db)
    return Response(
        content=export_service.to_csv_bytes(record.result_json),
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="scenario-{scenario_id}.csv"'},
    )
