from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime
from uuid import UUID

class CandidateBase(BaseModel):
    name: str
    skills: List[str] = Field(default_factory=list)
    experience_years: int = 0
    resume_text: str
    location: Optional[str] = None
    phone: Optional[str] = None

class CandidateCreate(CandidateBase):
    email: Optional[str] = None

class CandidateUpdate(BaseModel):
    name: Optional[str] = None
    skills: Optional[List[str]] = None
    experience_years: Optional[int] = None
    resume_text: Optional[str] = None
    location: Optional[str] = None
    phone: Optional[str] = None
    email: Optional[str] = None

class CandidateResponse(CandidateBase):
    id: UUID
    email: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    match_score: Optional[float] = None

    class Config:
        from_attributes = True
