from __future__ import annotations

import datetime as dt
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_project_or_404, require_project_role
from app.db.session import get_db
from app.models.calculation import CalculationResult
from app.models.project import Project
from app.models.scenario import Scenario, ScenarioRevision
from app.models.user import User
from app.schemas.scenario import ScenarioCreate, ScenarioOut, ScenarioUpdate
from app.services.calculation import CalculationError, calculate_scenario

router = APIRouter(tags=["scenarios"])


def _get_scenario_and_project(scenario_id: str, db: Session) -> tuple[Scenario, Project]:
    scenario = db.get(Scenario, scenario_id)
    if scenario is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Scenario not found")
    project = db.get(Project, scenario.project_id)
    return scenario, project


@router.get("/projects/{project_id}/scenarios", response_model=list[ScenarioOut])
def list_scenarios(
    project_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)
) -> list[ScenarioOut]:
    project = get_project_or_404(project_id, db)
    require_project_role(project, user, db, "viewer")
    return db.query(Scenario).filter(Scenario.project_id == project_id).all()


@router.post("/projects/{project_id}/scenarios", response_model=ScenarioOut, status_code=status.HTTP_201_CREATED)
def create_scenario(
    project_id: str,
    payload: ScenarioCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ScenarioOut:
    project = get_project_or_404(project_id, db)
    require_project_role(project, user, db, "editor")
    scenario = Scenario(
        project_id=project_id,
        name=payload.name,
        parent_scenario_id=payload.parent_scenario_id,
        created_by=user.id,
        inputs=payload.inputs.model_dump(mode="json"),
        rules=[r.model_dump(mode="json") for r in payload.rules],
    )
    db.add(scenario)
    db.commit()
    db.refresh(scenario)
    db.add(ScenarioRevision(scenario_id=scenario.id, changed_by=user.id, snapshot={"inputs": scenario.inputs, "rules": scenario.rules}))
    db.commit()
    return scenario


@router.get("/scenarios/{scenario_id}", response_model=ScenarioOut)
def get_scenario(scenario_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> ScenarioOut:
    scenario, project = _get_scenario_and_project(scenario_id, db)
    require_project_role(project, user, db, "viewer")
    return scenario


@router.put("/scenarios/{scenario_id}", response_model=ScenarioOut)
def update_scenario(
    scenario_id: str, payload: ScenarioUpdate, db: Session = Depends(get_db), user: User = Depends(get_current_user)
) -> ScenarioOut:
    scenario, project = _get_scenario_and_project(scenario_id, db)
    require_project_role(project, user, db, "editor")
    if payload.name is not None:
        scenario.name = payload.name
    if payload.inputs is not None:
        scenario.inputs = payload.inputs.model_dump(mode="json")
    if payload.rules is not None:
        scenario.rules = [r.model_dump(mode="json") for r in payload.rules]
    scenario.updated_at = dt.datetime.now(dt.timezone.utc)
    db.commit()
    db.refresh(scenario)
    db.add(
        ScenarioRevision(
            scenario_id=scenario.id, changed_by=user.id, snapshot={"inputs": scenario.inputs, "rules": scenario.rules}
        )
    )
    db.commit()
    return scenario


@router.delete("/scenarios/{scenario_id}", status_code=status.HTTP_204_NO_CONTENT, response_model=None)
def delete_scenario(scenario_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> None:
    scenario, project = _get_scenario_and_project(scenario_id, db)
    require_project_role(project, user, db, "editor")
    db.delete(scenario)
    db.commit()


@router.get("/scenarios/{scenario_id}/revisions")
def list_revisions(scenario_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> list[dict]:
    scenario, project = _get_scenario_and_project(scenario_id, db)
    require_project_role(project, user, db, "viewer")
    return [
        {"id": r.id, "changed_by": r.changed_by, "created_at": r.created_at.isoformat()}
        for r in scenario.revisions
    ]


@router.post("/scenarios/{scenario_id}/copy", response_model=ScenarioOut, status_code=status.HTTP_201_CREATED)
def copy_scenario(
    scenario_id: str,
    new_name: str = Query(default=None),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ScenarioOut:
    scenario, project = _get_scenario_and_project(scenario_id, db)
    require_project_role(project, user, db, "editor")
    copy = Scenario(
        project_id=scenario.project_id,
        name=new_name or f"{scenario.name} (copy)",
        parent_scenario_id=scenario.id,
        created_by=user.id,
        inputs=scenario.inputs,
        rules=scenario.rules,
    )
    db.add(copy)
    db.commit()
    db.refresh(copy)
    return copy


@router.post("/scenarios/{scenario_id}/calculate")
def calculate(scenario_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> dict:
    scenario, project = _get_scenario_and_project(scenario_id, db)
    require_project_role(project, user, db, "editor")
    try:
        result = calculate_scenario(scenario.inputs, scenario.rules)
    except CalculationError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, str(exc)) from exc

    status_value = "error" if result["errors"] else "done"
    record = CalculationResult(
        id=str(uuid.uuid4()),
        scenario_id=scenario.id,
        status=status_value,
        result_json=result,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return _result_payload(record, scenario, project)


@router.get("/scenarios/{scenario_id}/result")
def get_result(scenario_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> dict:
    scenario, project = _get_scenario_and_project(scenario_id, db)
    require_project_role(project, user, db, "viewer")
    record = (
        db.query(CalculationResult)
        .filter(CalculationResult.scenario_id == scenario_id)
        .order_by(CalculationResult.created_at.desc())
        .first()
    )
    if record is None:
        raise HTTPException(
            status.HTTP_404_NOT_FOUND,
            "No calculation has been run for this scenario yet. POST /scenarios/{id}/calculate first.",
        )
    return _result_payload(record, scenario, project)


@router.get("/projects/{project_id}/compare")
def compare_scenarios(
    project_id: str,
    scenario_ids: str = Query(..., description="Comma-separated scenario ids"),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> dict:
    project = get_project_or_404(project_id, db)
    require_project_role(project, user, db, "viewer")
    ids = [s.strip() for s in scenario_ids.split(",") if s.strip()]
    rows = []
    for sid in ids:
        scenario = db.get(Scenario, sid)
        if scenario is None or scenario.project_id != project_id:
            rows.append({"scenario_id": sid, "name": None, "error": "Scenario not found in this project"})
            continue
        record = (
            db.query(CalculationResult)
            .filter(CalculationResult.scenario_id == sid)
            .order_by(CalculationResult.created_at.desc())
            .first()
        )
        if record is None:
            rows.append({"scenario_id": sid, "name": scenario.name, "error": "Not calculated yet"})
            continue
        indicators = record.result_json.get("indicators", {})
        rows.append(
            {
                "scenario_id": sid,
                "name": scenario.name,
                "status": record.status,
                "indicators": indicators,
                "warnings_count": len(record.result_json.get("warnings", [])),
                "errors_count": len(record.result_json.get("errors", [])),
                "calculated_at": record.created_at.isoformat(),
            }
        )
    return {"project_id": project_id, "rows": rows}


def _result_payload(record: CalculationResult, scenario: Scenario, project: Project) -> dict:
    return {
        "id": record.id,
        "project_id": project.id,
        "scenario_id": scenario.id,
        "created_at": record.created_at.isoformat(),
        "status": record.status,
        **record.result_json,
    }
