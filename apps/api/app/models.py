from datetime import datetime, timezone
from typing import Optional
from sqlmodel import SQLModel, Field
from sqlalchemy import Column, JSON, UniqueConstraint
from uuid import uuid4

def uid(): return str(uuid4())
def now(): return datetime.now(timezone.utc)
class Project(SQLModel, table=True):
    id: str = Field(default_factory=uid, primary_key=True)
    title: str
    created_at: datetime = Field(default_factory=now)
class Blueprint(SQLModel, table=True):
    id: str = Field(default_factory=uid, primary_key=True)
    project_id: str = Field(index=True, foreign_key='project.id')
    filename: str
    local_path: str
    preview_path: str
    width: int
    height: int
    created_at: datetime = Field(default_factory=now)
class Layout(SQLModel, table=True):
    id: str = Field(default_factory=uid, primary_key=True)
    blueprint_id: str = Field(index=True, foreign_key='blueprint.id')
    version: int = 1
    verified: bool = False
    geometry: dict = Field(default_factory=dict, sa_type=JSON)
    created_at: datetime = Field(default_factory=now)
class Render(SQLModel, table=True):
    id: str = Field(default_factory=uid, primary_key=True)
    blueprint_id: str = Field(index=True, foreign_key='blueprint.id')
    layout_id: str
    camera: dict = Field(default_factory=dict, sa_type=JSON)
    prompt: str
    status: str = 'queued'
    image_path: Optional[str] = None
    error: Optional[str] = None
    provider_job_id: Optional[str] = None
    created_at: datetime = Field(default_factory=now)

class WallAnnotation(SQLModel, table=True):
    id: str = Field(default_factory=uid, primary_key=True)
    blueprint_id: str = Field(index=True, foreign_key='blueprint.id')
    candidate_key: str = Field(index=True)
    label: str
    coordinates: dict = Field(default_factory=dict, sa_type=JSON)
    created_at: datetime = Field(default_factory=now)

class ModelWallCorrection(SQLModel, table=True):
    id: str = Field(default_factory=uid, primary_key=True)
    blueprint_id: str = Field(index=True, foreign_key='blueprint.id')
    model_wall_id: str = Field(index=True)
    action: str
    original: dict = Field(default_factory=dict, sa_type=JSON)
    corrected: dict = Field(default_factory=dict, sa_type=JSON)
    layout_version: int
    created_at: datetime = Field(default_factory=now)

class FusionCandidateReview(SQLModel,table=True):
    """Append-only human decisions tied to the original image and model proposal."""
    id: str = Field(default_factory=uid,primary_key=True)
    blueprint_id: str = Field(index=True,foreign_key='blueprint.id')
    preview_sha256: str = Field(index=True)
    candidate_id: str = Field(index=True)
    category: str
    decision: str
    candidate: dict = Field(default_factory=dict,sa_type=JSON)
    input_manifest: dict = Field(default_factory=dict,sa_type=JSON)
    created_at: datetime = Field(default_factory=now)

class ExtractionEvaluation(SQLModel,table=True):
    """Immutable source-bound baseline + optionally reviewed reference and metrics."""
    id: str = Field(default_factory=uid,primary_key=True)
    blueprint_id: str = Field(index=True,foreign_key='blueprint.id')
    image_sha256: str = Field(index=True)
    provider: str
    base_layout_version: int
    baseline: dict = Field(default_factory=dict,sa_type=JSON)
    reference: dict = Field(default_factory=dict,sa_type=JSON)
    metrics: dict = Field(default_factory=dict,sa_type=JSON)
    correction_seconds: Optional[int] = None
    notes: str = ''
    status: str = 'baseline'
    created_at: datetime = Field(default_factory=now)
    completed_at: Optional[datetime] = None

class PlanGraphRevision(SQLModel, table=True):
    """Append-only canonical plan snapshots; never overwrite Layout.geometry."""
    __table_args__ = (UniqueConstraint('blueprint_id','version',name='uq_plan_revision_blueprint_version'),)
    id: str = Field(default_factory=uid,primary_key=True)
    blueprint_id: str = Field(index=True,foreign_key='blueprint.id')
    source_layout_id: str
    source_layout_version: int
    version: int
    parent_revision_id: Optional[str] = None
    operation: dict = Field(default_factory=dict,sa_type=JSON)
    graph: dict = Field(default_factory=dict,sa_type=JSON)
    created_at: datetime = Field(default_factory=now)

class WorkspaceRevision(SQLModel, table=True):
    __table_args__ = (UniqueConstraint('blueprint_id','version',name='uq_workspace_version'),)
    id: str = Field(default_factory=uid,primary_key=True)
    blueprint_id: str = Field(index=True,foreign_key='blueprint.id')
    version: int
    document: dict = Field(sa_type=JSON)
    created_at: datetime = Field(default_factory=now)

class PlanRevision(SQLModel, table=True):
    __table_args__ = (UniqueConstraint('blueprint_id','revision',name='uq_plan_revision'),)
    id: str = Field(default_factory=uid,primary_key=True)
    blueprint_id: str = Field(index=True,foreign_key='blueprint.id')
    revision: int
    model: dict = Field(sa_type=JSON)
    created_at: datetime = Field(default_factory=now)


class SceneRevision(SQLModel, table=True):
    __table_args__ = (UniqueConstraint("blueprint_id", "revision"),)
    id: str = Field(default_factory=uid, primary_key=True)
    blueprint_id: str = Field(index=True, foreign_key="blueprint.id")
    revision: int
    plan_revision: int
    config: dict = Field(sa_type=JSON)


class SceneRenderJob(SQLModel, table=True):
    __table_args__ = (UniqueConstraint("blueprint_id", "request_key"),)
    id: str = Field(default_factory=uid, primary_key=True)
    blueprint_id: str = Field(index=True, foreign_key="blueprint.id")
    request_key: str
    input_hash: str
    scene_revision: int
    plan_revision: int
    view_id: str
    name: str
    prompt: str
    provider_model: str
    status: str = "submitting"
    provider_job_id: str = ""
    status_url: str = ""
    response_url: str = ""
    error: str | None = None
    created_at: datetime = Field(default_factory=now)


class PlanReview(SQLModel, table=True):
    """Append-only local review/reopening receipts for one immutable plan revision."""
    id: str = Field(default_factory=uid, primary_key=True)
    blueprint_id: str = Field(index=True, foreign_key='blueprint.id')
    revision: int = Field(index=True)
    model_hash: str
    accepted: bool
    elevations: str = 'assumed'
    created_at: datetime = Field(default_factory=now)


class FloorPair(SQLModel, table=True):
    project_id: str = Field(primary_key=True, foreign_key='project.id')
    first: str
    second: str
    regions: dict = Field(default_factory=dict, sa_type=JSON)



class FloorAlignment(SQLModel, table=True):
    project_id: str = Field(primary_key=True, foreign_key="project.id")
    transform: dict = Field(sa_type=JSON)


class StairLandings(SQLModel, table=True):
    project_id: str = Field(primary_key=True, foreign_key="project.id")
    endpoints: dict = Field(default_factory=dict, sa_type=JSON)


class DesignVariant(SQLModel, table=True):
    blueprint_id: str = Field(primary_key=True, foreign_key="blueprint.id")
    source_id: str = Field(index=True, foreign_key="blueprint.id")
    title: str
    plan_revision: int
    scene_revision: int
    metrics: dict = Field(default_factory=dict, sa_type=JSON)


class ExtractionJob(SQLModel, table=True):
    id: str = Field(primary_key=True)
    blueprint_id: str = Field(index=True, foreign_key="blueprint.id")
    expected_revision: int
    options: dict = Field(sa_type=JSON)
    status: str = Field(default="waiting", index=True)
    error: str | None = None
    code: int = 0
    created_at: datetime = Field(default_factory=now)
