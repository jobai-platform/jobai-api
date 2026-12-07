from datetime import date, datetime
from typing import Optional
from uuid import UUID

from pydantic import BaseModel, Field

from app.domain.job_search.application import Application, ApplicationStatus


class JobSearchRequest(BaseModel):
    """Request schema for job search."""
    keywords: str = Field(..., min_length=1, max_length=255)
    location: str = Field(..., min_length=1, max_length=255)
    limit: int = Field(default=25, ge=1, le=100)
    remote_only: bool = Field(default=False)
    date_posted_within_days: Optional[int] = Field(default=7, ge=1, le=30)
    easy_apply_only: Optional[bool] = Field(default=None)


class ScrapedJobSchema(BaseModel):
    """Response schema for a single job posting."""
    job_id: str
    title: str
    company: str
    location: str
    description: str
    url: str
    source: str
    apply_url: Optional[str] = None
    company_url: Optional[str] = None
    posted_at: Optional[date] = None
    is_remote: Optional[bool] = None
    job_type: Optional[str] = None
    insights: Optional[str] = None
    skills: list[str] = []

    model_config = {"from_attributes": True}


class JobSearchResponse(BaseModel):
    """Response schema for job search endpoint."""
    jobs: list[ScrapedJobSchema]
    total: int
    keywords: str
    location: str
    source: str
    has_results: bool


class JobPostingResponse(BaseModel):
    id: UUID
    external_id: str
    source: str
    business_account_id: UUID | None = None
    title: str
    company: str
    location: str
    description: str
    url: str
    apply_url: str | None = None
    company_url: str | None = None
    posted_at: date | None = None
    is_remote: bool | None = None
    job_type: str | None = None
    insights: str | None = None
    salary_min: float | None = None
    salary_max: float | None = None
    salary_currency: str | None = None
    skills: list[str]
    created_at: datetime | None = None
    deleted_at: datetime | None = None
    is_deleted: bool


class CreateApplicationRequest(BaseModel):
    job_posting_id: UUID
    cover_letter: str | None = Field(default=None, max_length=10000)


class ApplicationResponse(BaseModel):
    id: UUID
    candidate_id: UUID
    job_posting_id: UUID
    status: ApplicationStatus
    cover_letter: str | None = None
    created_at: datetime | None = None
    is_job_posting_deleted: bool = False
    job_posting_deleted_at: datetime | None = None

    @classmethod
    def from_domain(cls, application: Application) -> "ApplicationResponse":
        return cls(
            id=application.id,
            candidate_id=application.candidate_id,
            job_posting_id=application.job_posting_id,
            status=application.status,
            cover_letter=application.cover_letter,
            created_at=application.created_at,
            is_job_posting_deleted=application.is_job_posting_deleted,
            job_posting_deleted_at=application.job_posting_deleted_at,
        )


# ---------------------------------------------------------------------------
# SearchAgent schemas
# ---------------------------------------------------------------------------

class SearchAgentCreateRequest(BaseModel):
    keywords: str = Field(..., min_length=1, max_length=255)
    location: str = Field(..., min_length=1, max_length=255)
    remote_only: bool = Field(default=False)
    date_posted_within_days: int = Field(default=7, ge=1, le=30)
    limit: int = Field(default=25, ge=1, le=100)
    easy_apply_only: Optional[bool] = Field(
        default=None,
        description="null = both, true = Easy Apply only, false = external ATS only",
    )


class SearchAgentUpdateRequest(BaseModel):
    keywords: Optional[str] = Field(default=None, min_length=1, max_length=255)
    location: Optional[str] = Field(default=None, min_length=1, max_length=255)
    remote_only: Optional[bool] = None
    date_posted_within_days: Optional[int] = Field(default=None, ge=1, le=30)
    limit: Optional[int] = Field(default=None, ge=1, le=100)
    easy_apply_only: Optional[bool] = None


class SearchAgentResponse(BaseModel):
    id: UUID
    candidate_id: UUID
    keywords: str
    location: str
    remote_only: bool
    date_posted_within_days: int
    limit: int
    easy_apply_only: Optional[bool] = None
    is_active: bool
    last_run_at: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class RunSearchAgentResponse(BaseModel):
    agent: SearchAgentResponse
    jobs_found: int
