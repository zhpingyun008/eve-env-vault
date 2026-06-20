"""Environment and variable routes for Env Vault."""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import User, Environment, EnvVariable, Project, ProjectMember, VersionHistory
from ..schemas import (
    EnvironmentCreate,
    EnvironmentResponse,
    VarsUpdateRequest,
    VarsResponse,
    HistoryEntry,
)
from ..auth import get_current_user

router = APIRouter(prefix="/api/projects/{project_id}/envs", tags=["environments"])


def _can_access(project_id: str, user_id: str, db: Session) -> Project:
    project = db.query(Project).filter(Project.id == project_id).first()
    if not project:
        raise HTTPException(status_code=404, detail="Project not found")
    membership = (
        db.query(ProjectMember)
        .filter(
            ProjectMember.project_id == project_id,
            ProjectMember.user_id == user_id,
        )
        .first()
    )
    if not membership and project.owner_id != user_id:
        raise HTTPException(status_code=403, detail="Not a member of this project")
    return project


@router.get("", response_model=list[EnvironmentResponse])
def list_environments(
    project_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _can_access(project_id, current_user.id, db)
    envs = db.query(Environment).filter(Environment.project_id == project_id).all()
    return [EnvironmentResponse.model_validate(e) for e in envs]


@router.post("", response_model=EnvironmentResponse)
def create_environment(
    project_id: str,
    req: EnvironmentCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _can_access(project_id, current_user.id, db)
    existing = (
        db.query(Environment)
        .filter(
            Environment.project_id == project_id,
            Environment.name == req.name,
        )
        .first()
    )
    if existing:
        raise HTTPException(status_code=400, detail="Environment already exists")
    env = Environment(name=req.name, project_id=project_id)
    db.add(env)
    db.commit()
    db.refresh(env)
    return EnvironmentResponse.model_validate(env)


@router.get("/{env_name}/vars", response_model=VarsResponse)
def get_vars(
    project_id: str,
    env_name: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _can_access(project_id, current_user.id, db)
    env = (
        db.query(Environment)
        .filter(
            Environment.project_id == project_id,
            Environment.name == env_name,
        )
        .first()
    )
    if not env:
        raise HTTPException(status_code=404, detail="Environment not found")

    variables = (
        db.query(EnvVariable).filter(EnvVariable.environment_id == env.id).all()
    )
    if not variables:
        return VarsResponse(
            encrypted_data="", nonce="", tag="", key_id=""
        )

    # Merge all variables into one encrypted blob (for simplicity in MVP)
    # In production, each variable could be individually encrypted
    # For now, return the latest
    latest = max(variables, key=lambda v: v.updated_at)
    return VarsResponse(
        encrypted_data=latest.encrypted_data,
        nonce=latest.nonce,
        tag=latest.tag,
        key_id=latest.key_id,
        updated_at=latest.updated_at,
        updated_by=latest.updated_by,
    )


@router.put("/{env_name}/vars", response_model=VarsResponse)
def update_vars(
    project_id: str,
    env_name: str,
    req: VarsUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _can_access(project_id, current_user.id, db)
    env = (
        db.query(Environment)
        .filter(
            Environment.project_id == project_id,
            Environment.name == env_name,
        )
        .first()
    )
    if not env:
        raise HTTPException(status_code=404, detail="Environment not found")

    now = datetime.now(timezone.utc)

    # Save version history
    history_entry = VersionHistory(
        environment_id=env.id,
        encrypted_data=req.encrypted_data,
        nonce=req.nonce,
        tag=req.tag,
        key_id=req.key_id,
        message="Updated via CLI/Web",
        created_at=now,
        created_by=current_user.id,
    )
    db.add(history_entry)

    # Upsert current vars
    existing = (
        db.query(EnvVariable).filter(EnvVariable.environment_id == env.id).first()
    )
    if existing:
        existing.encrypted_data = req.encrypted_data
        existing.nonce = req.nonce
        existing.tag = req.tag
        existing.key_id = req.key_id
        existing.updated_at = now
        existing.updated_by = current_user.id
    else:
        var = EnvVariable(
            environment_id=env.id,
            encrypted_data=req.encrypted_data,
            nonce=req.nonce,
            tag=req.tag,
            key_id=req.key_id,
            updated_at=now,
            updated_by=current_user.id,
        )
        db.add(var)

    db.commit()
    return VarsResponse(
        encrypted_data=req.encrypted_data,
        nonce=req.nonce,
        tag=req.tag,
        key_id=req.key_id,
        updated_at=now,
        updated_by=current_user.id,
    )


@router.get("/{env_name}/history", response_model=list[HistoryEntry])
def get_history(
    project_id: str,
    env_name: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    _can_access(project_id, current_user.id, db)
    env = (
        db.query(Environment)
        .filter(
            Environment.project_id == project_id,
            Environment.name == env_name,
        )
        .first()
    )
    if not env:
        raise HTTPException(status_code=404, detail="Environment not found")

    history = (
        db.query(VersionHistory)
        .filter(VersionHistory.environment_id == env.id)
        .order_by(VersionHistory.created_at.desc())
        .all()
    )
    return [HistoryEntry.model_validate(h) for h in history]
