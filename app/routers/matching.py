from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from uuid import UUID

from app.database import get_db
from app.services.matching_service import MatchingService
from app.schemas.matching import (
    CandidateRecommendationsResponse, 
    JobCandidatesResponse, 
    MatchAnalysisRequest, 
    MatchAnalysisResponse
)

router = APIRouter(prefix="", tags=["Matching"])

@router.get("/candidates/{candidate_id}/recommendations", response_model=CandidateRecommendationsResponse)
def get_candidate_recommendations(
    candidate_id: UUID, 
    limit: int = Query(10, ge=1, le=50),
    db: Session = Depends(get_db)
):
    matching_service = MatchingService(db)
    recommendations = matching_service.find_best_jobs_for_candidate(candidate_id, limit=limit)
    
    return {
        "candidate_id": candidate_id,
        "recommendations": recommendations
    }

@router.get("/jobs/{job_id}/candidates", response_model=JobCandidatesResponse)
def get_job_candidates(
    job_id: UUID, 
    limit: int = Query(10, ge=1, le=50),
    db: Session = Depends(get_db)
):
    matching_service = MatchingService(db)
    candidates = matching_service.find_best_candidates_for_job(job_id, limit=limit)
    
    return {
        "job_id": job_id,
        "candidates": candidates
    }

@router.post("/match/analyze", response_model=MatchAnalysisResponse)
def analyze_match(
    request: MatchAnalysisRequest,
    db: Session = Depends(get_db)
):
    matching_service = MatchingService(db)
    result = matching_service.analyze_match(request.job_id, request.candidate_id)
    return result
