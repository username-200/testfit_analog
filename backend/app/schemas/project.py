from __future__ import annotations

import datetime as dt

from pydantic import BaseModel, Field


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255)
    description: str = ""


class ProjectUpdate(BaseModel):
    name: str | None = None
    description: str | None = None


class ProjectOut(BaseModel):
    id: str
    name: str
    description: str
    owner_id: str
    role: str = "owner"
    created_at: dt.datetime
    updated_at: dt.datetime

    model_config = {"from_attributes": True}


class ProjectMemberCreate(BaseModel):
    email: str
    role: str = Field(pattern="^(owner|editor|viewer)$")


class ProjectMemberOut(BaseModel):
    id: str
    user_id: str
    email: str
    role: str

    model_config = {"from_attributes": True}
