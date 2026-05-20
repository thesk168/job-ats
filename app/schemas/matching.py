from pydantic import BaseModel
from typing import List
from uuid import UUID
from .job import JobResponse
from .candidate import CandidateResponse

class JobRecommendation(BaseModel):
    rank: int
    match_score: float
    job: JobResponse

class CandidateRecommendation(BaseModel):
    rank: int
    match_score: float
    candidate: CandidateResponse

class CandidateRecommendationsResponse(BaseModel):
    candidate_id: UUID
    recommendations: List[JobRecommendation]

class JobCandidatesResponse(BaseModel):
    job_id: UUID
    candidates: List[CandidateRecommendation]

class MatchAnalysisRequest(BaseModel):
    job_id: UUID
    candidate_id: UUID

class MatchAnalysisResponse(BaseModel):
    job_id: UUID
    candidate_id: UUID
    match_score: float
    interpretation: str
