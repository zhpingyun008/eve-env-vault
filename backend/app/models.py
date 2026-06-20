"""SQLAlchemy models for Env Vault."""
import uuid
from datetime import datetime, timezone

from sqlalchemy import Column, String, Text, DateTime, ForeignKey, Integer, Boolean
from sqlalchemy.orm import relationship

from .database import Base


def _uuid():
    return str(uuid.uuid4())


def _utcnow():
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id = Column(String, primary_key=True, default=_uuid)
    email = Column(String, unique=True, index=True, nullable=False)
    hashed_password = Column(String, nullable=False)
    name = Column(String, nullable=False)
    created_at = Column(DateTime, default=_utcnow)
    is_admin = Column(Boolean, default=False)

    projects = relationship("Project", secondary="project_members", back_populates="members")


class Project(Base):
    __tablename__ = "projects"

    id = Column(String, primary_key=True, default=_uuid)
    name = Column(String, nullable=False)
    description = Column(Text, default="")
    created_at = Column(DateTime, default=_utcnow)
    owner_id = Column(String, ForeignKey("users.id"), nullable=False)

    owner = relationship("User", foreign_keys=[owner_id])
    members = relationship("User", secondary="project_members", back_populates="projects")
    environments = relationship("Environment", back_populates="project", cascade="all, delete-orphan")


class ProjectMember(Base):
    __tablename__ = "project_members"

    id = Column(String, primary_key=True, default=_uuid)
    project_id = Column(String, ForeignKey("projects.id"), nullable=False)
    user_id = Column(String, ForeignKey("users.id"), nullable=False)
    role = Column(String, default="member")  # owner / admin / member


class Environment(Base):
    __tablename__ = "environments"

    id = Column(String, primary_key=True, default=_uuid)
    name = Column(String, nullable=False)  # dev / staging / prod
    project_id = Column(String, ForeignKey("projects.id"), nullable=False)
    created_at = Column(DateTime, default=_utcnow)

    project = relationship("Project", back_populates="environments")
    variables = relationship("EnvVariable", back_populates="environment", cascade="all, delete-orphan")
    history = relationship("VersionHistory", back_populates="environment", cascade="all, delete-orphan")


class EnvVariable(Base):
    __tablename__ = "env_variables"

    id = Column(String, primary_key=True, default=_uuid)
    environment_id = Column(String, ForeignKey("environments.id"), nullable=False)
    # Encrypted blob — server never sees plaintext
    encrypted_data = Column(Text, nullable=False)
    # Nonce for AES-GCM
    nonce = Column(String, nullable=False)
    # Associated data tag (e.g. environment_id for authenticity)
    tag = Column(String, nullable=False)
    # Key identifier so the client picks the right key
    key_id = Column(String, nullable=False)
    updated_at = Column(DateTime, default=_utcnow)
    updated_by = Column(String, ForeignKey("users.id"))

    environment = relationship("Environment", back_populates="variables")


class VersionHistory(Base):
    __tablename__ = "version_history"

    id = Column(String, primary_key=True, default=_uuid)
    environment_id = Column(String, ForeignKey("environments.id"), nullable=False)
    encrypted_data = Column(Text, nullable=False)
    nonce = Column(String, nullable=False)
    tag = Column(String, nullable=False)
    key_id = Column(String, nullable=False)
    message = Column(String, default="")
    created_at = Column(DateTime, default=_utcnow)
    created_by = Column(String, ForeignKey("users.id"))

    environment = relationship("Environment", back_populates="history")
