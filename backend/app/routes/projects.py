"""Project routes for Env Vault."""
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import User, Project, ProjectMember, Environment
from ..schemas import (
    ProjectCreate,
    ProjectResponse,
    ProjectDetailResponse,
    UserResponse,
    AddMemberRequest,
    MemberResponse,
)
from ..auth import get_current_user

router = APIRouter(prefix="/api/projects", tags=["projects"])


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


@router.get("", response_model=list[ProjectResponse])
def list_projects(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    # Projects where user is owner or member
    member_project_ids = [
        pm.project_id
        for pm in db.query(ProjectMember).filter(ProjectMember.user_id == current_user.id).all()
    ]
    projects = (
        db.query(Project)
        .filter(
            (Project.owner_id == current_user.id) | (Project.id.in_(member_project_ids))
        )
        .all()
    )
    result = []
    for p in projects:
        member_count = (
            db.query(ProjectMember).filter(ProjectMember.project_id == p.id).count()
        )
        resp = ProjectResponse.model_validate(p)
        resp.member_count = member_count
        result.append(resp)
    return result


@router.post("", response_model=ProjectResponse)
def create_project(
    req: ProjectCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project = Project(name=req.name, description=req.description, owner_id=current_user.id)
    db.add(project)
    db.flush()
    # Add owner as member
    pm = ProjectMember(project_id=project.id, user_id=current_user.id, role="owner")
    db.add(pm)
    # Create default environments
    for env_name in ["dev", "staging", "prod"]:
        env = Environment(name=env_name, project_id=project.id)
        db.add(env)
    db.commit()
    db.refresh(project)
    resp = ProjectResponse.model_validate(project)
    resp.member_count = 1
    return resp


@router.get("/{project_id}", response_model=ProjectDetailResponse)
def get_project(
    project_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project = _can_access(project_id, current_user.id, db)
    members = (
        db.query(User)
        .join(ProjectMember, ProjectMember.user_id == User.id)
        .filter(ProjectMember.project_id == project_id)
        .all()
    )
    resp = ProjectDetailResponse.model_validate(project)
    resp.members = [UserResponse.model_validate(m) for m in members]
    resp.member_count = len(members)
    return resp


@router.post("/{project_id}/members", response_model=MemberResponse)
def add_member(
    project_id: str,
    req: AddMemberRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project = _can_access(project_id, current_user.id, db)
    if project.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Only owner can add members")
    user = db.query(User).filter(User.email == req.email).first()
    if not user:
        raise HTTPException(status_code=404, detail="User not found")
    existing = (
        db.query(ProjectMember)
        .filter(
            ProjectMember.project_id == project_id,
            ProjectMember.user_id == user.id,
        )
        .first()
    )
    if existing:
        raise HTTPException(status_code=400, detail="User already a member")
    pm = ProjectMember(project_id=project_id, user_id=user.id, role=req.role)
    db.add(pm)
    db.commit()
    return MemberResponse(id=user.id, email=user.email, name=user.name, role=req.role)


@router.delete("/{project_id}/members/{user_id}")
def remove_member(
    project_id: str,
    user_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    project = _can_access(project_id, current_user.id, db)
    if project.owner_id != current_user.id:
        raise HTTPException(status_code=403, detail="Only owner can remove members")
    pm = (
        db.query(ProjectMember)
        .filter(
            ProjectMember.project_id == project_id,
            ProjectMember.user_id == user_id,
        )
        .first()
    )
    if not pm:
        raise HTTPException(status_code=404, detail="Member not found")
    db.delete(pm)
    db.commit()
    return {"detail": "Member removed"}
