from __future__ import annotations

import datetime as dt

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_project_or_404, get_user_role, require_project_role
from app.db.session import get_db
from app.models.project import Project, ProjectMember
from app.models.user import User
from app.schemas.project import (
    ProjectCreate,
    ProjectMemberCreate,
    ProjectMemberOut,
    ProjectOut,
    ProjectUpdate,
)

router = APIRouter(prefix="/projects", tags=["projects"])


def _project_out(project: Project, role: str) -> ProjectOut:
    out = ProjectOut.model_validate(project)
    out.role = role
    return out


@router.get("", response_model=list[ProjectOut])
def list_projects(db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> list[ProjectOut]:
    owned = db.query(Project).filter(Project.owner_id == user.id).all()
    member_project_ids = [m.project_id for m in db.query(ProjectMember).filter(ProjectMember.user_id == user.id)]
    shared = db.query(Project).filter(Project.id.in_(member_project_ids)).all() if member_project_ids else []
    seen = {}
    for p in owned:
        seen[p.id] = _project_out(p, "owner")
    for p in shared:
        if p.id not in seen:
            role = get_user_role(p, user, db) or "viewer"
            seen[p.id] = _project_out(p, role)
    return list(seen.values())


@router.post("", response_model=ProjectOut, status_code=status.HTTP_201_CREATED)
def create_project(
    payload: ProjectCreate, db: Session = Depends(get_db), user: User = Depends(get_current_user)
) -> ProjectOut:
    project = Project(name=payload.name, description=payload.description, owner_id=user.id)
    db.add(project)
    db.commit()
    db.refresh(project)
    return _project_out(project, "owner")


@router.get("/{project_id}", response_model=ProjectOut)
def get_project(project_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> ProjectOut:
    project = get_project_or_404(project_id, db)
    role = require_project_role(project, user, db, "viewer")
    return _project_out(project, role)


@router.put("/{project_id}", response_model=ProjectOut)
def update_project(
    project_id: str, payload: ProjectUpdate, db: Session = Depends(get_db), user: User = Depends(get_current_user)
) -> ProjectOut:
    project = get_project_or_404(project_id, db)
    role = require_project_role(project, user, db, "editor")
    if payload.name is not None:
        project.name = payload.name
    if payload.description is not None:
        project.description = payload.description
    project.updated_at = dt.datetime.now(dt.timezone.utc)
    db.commit()
    db.refresh(project)
    return _project_out(project, role)


@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT, response_model=None)
def delete_project(project_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)) -> None:
    project = get_project_or_404(project_id, db)
    require_project_role(project, user, db, "owner")
    db.delete(project)
    db.commit()


@router.get("/{project_id}/members", response_model=list[ProjectMemberOut])
def list_members(
    project_id: str, db: Session = Depends(get_db), user: User = Depends(get_current_user)
) -> list[ProjectMemberOut]:
    project = get_project_or_404(project_id, db)
    require_project_role(project, user, db, "viewer")
    out = []
    owner = db.get(User, project.owner_id)
    if owner:
        out.append(ProjectMemberOut(id="owner", user_id=owner.id, email=owner.email, role="owner"))
    for m in project.members:
        member_user = db.get(User, m.user_id)
        if member_user:
            out.append(ProjectMemberOut(id=m.id, user_id=member_user.id, email=member_user.email, role=m.role))
    return out


@router.post("/{project_id}/members", response_model=ProjectMemberOut, status_code=status.HTTP_201_CREATED)
def add_member(
    project_id: str,
    payload: ProjectMemberCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
) -> ProjectMemberOut:
    project = get_project_or_404(project_id, db)
    require_project_role(project, user, db, "owner")
    target = db.query(User).filter(User.email == payload.email).first()
    if target is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "No user with that email")
    if target.id == project.owner_id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "User is already the project owner")
    existing = (
        db.query(ProjectMember)
        .filter(ProjectMember.project_id == project_id, ProjectMember.user_id == target.id)
        .first()
    )
    if existing:
        existing.role = payload.role
        db.commit()
        db.refresh(existing)
        return ProjectMemberOut(id=existing.id, user_id=target.id, email=target.email, role=existing.role)
    member = ProjectMember(project_id=project_id, user_id=target.id, role=payload.role)
    db.add(member)
    db.commit()
    db.refresh(member)
    return ProjectMemberOut(id=member.id, user_id=target.id, email=target.email, role=member.role)
