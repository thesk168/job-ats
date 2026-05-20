from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime
from uuid import UUID

class JobBase(BaseModel):
    title: str
    description: str
    skills: List[str] = Field(default_factory=list)
    company_name: str
    location: Optional[str] = None
    salary_min: Optional[int] = None
    salary_max: Optional[int] = None
    experience_level: str = "mid"

class JobCreate(JobBase):
    pass

class JobUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    skills: Optional[List[str]] = None
    company_name: Optional[str] = None
    location: Optional[str] = None
    salary_min: Optional[int] = None
    salary_max: Optional[int] = None
    experience_level: Optional[str] = None

class JobResponse(JobBase):
    id: UUID
    company_name: str
    created_at: datetime
    updated_at: datetime
    match_score: Optional[float] = None

    class Config:
        from_attributes = True
