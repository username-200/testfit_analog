from __future__ import annotations

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt import PyJWTError
from sqlalchemy.orm import Session

from app.core.security import decode_access_token
from app.db.session import get_db
from app.models.project import Project, ProjectMember
from app.models.user import User

bearer_scheme = HTTPBearer(auto_error=False)

ROLE_RANK = {"viewer": 0, "editor": 1, "owner": 2}


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if credentials is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Not authenticated")
    try:
        payload = decode_access_token(credentials.credentials)
    except PyJWTError as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Invalid or expired token") from exc
    user = db.get(User, payload.get("sub"))
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "User not found")
    return user


def get_project_or_404(project_id: str, db: Session) -> Project:
    project = db.get(Project, project_id)
    if project is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Project not found")
    return project


def get_user_role(project: Project, user: User, db: Session) -> str | None:
    if project.owner_id == user.id:
        return "owner"
    member = (
        db.query(ProjectMember)
        .filter(ProjectMember.project_id == project.id, ProjectMember.user_id == user.id)
        .first()
    )
    return member.role if member else None


def require_project_role(project: Project, user: User, db: Session, min_role: str = "viewer") -> str:
    role = get_user_role(project, user, db)
    if role is None or ROLE_RANK.get(role, -1) < ROLE_RANK.get(min_role, 0):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Insufficient permissions on this project")
    return role
