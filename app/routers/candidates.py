import math
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import Optional, List
from uuid import UUID

from app.database import get_db
from app.models.candidate import Candidate
from app.schemas.candidate import CandidateCreate, CandidateUpdate, CandidateResponse
from app.services.embedding_service import EmbeddingService

router = APIRouter(prefix="/candidates", tags=["Candidates"])

@router.post("", response_model=CandidateResponse, status_code=201)
def create_candidate(candidate: CandidateCreate, db: Session = Depends(get_db)):
    # Check if email exists
    if candidate.email:
        existing = db.query(Candidate).filter(Candidate.email == candidate.email).first()
        if existing:
            raise HTTPException(status_code=400, detail="Email already registered")

    db_candidate = Candidate(**candidate.model_dump())
    
    # Generate embedding
    embedding_service = EmbeddingService()
    try:
        db_candidate.embedding = embedding_service.generate_candidate_embedding(db_candidate)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to generate embedding: {e}")

    db.add(db_candidate)
    db.commit()
    db.refresh(db_candidate)
    return db_candidate

@router.get("", response_model=dict)
def list_candidates(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    skills: Optional[str] = Query(None, description="Comma-separated skills to filter by"),
    experience_years: Optional[int] = None,
    location: Optional[str] = None,
    db: Session = Depends(get_db)
):
    query = db.query(Candidate)

    if skills:
        skill_list = [s.strip() for s in skills.split(',')]
        for skill in skill_list:
            query = query.filter(Candidate.skills.any(skill))
    
    if experience_years is not None:
        query = query.filter(Candidate.experience_years >= experience_years)
        
    if location:
        query = query.filter(Candidate.location.ilike(f"%{location}%"))

    total = query.count()
    total_pages = math.ceil(total / limit)
    offset = (page - 1) * limit

    candidates = query.offset(offset).limit(limit).all()

    # Convert to CandidateResponse so Pydantic can serialize correctly
    from app.schemas.candidate import CandidateResponse
    candidates_response = [CandidateResponse.model_validate(c) for c in candidates]

    return {
        "candidates": candidates_response,
        "total": total,
        "page": page,
        "limit": limit,
        "total_pages": total_pages
    }

@router.get("/{candidate_id}", response_model=CandidateResponse)
def get_candidate(candidate_id: UUID, db: Session = Depends(get_db)):
    candidate = db.query(Candidate).filter(Candidate.id == candidate_id).first()
    if not candidate:
        raise HTTPException(status_code=404, detail="Candidate not found")
    return candidate

@router.put("/{candidate_id}", response_model=CandidateResponse)
def update_candidate(candidate_id: UUID, candidate_update: CandidateUpdate, db: Session = Depends(get_db)):
    db_candidate = db.query(Candidate).filter(Candidate.id == candidate_id).first()
    if not db_candidate:
        raise HTTPException(status_code=404, detail="Candidate not found")
        
    update_data = candidate_update.model_dump(exclude_unset=True)
    needs_re_embedding = False
    
    # Check email uniqueness if updating
    if "email" in update_data and update_data["email"] is not None:
        existing = db.query(Candidate).filter(Candidate.email == update_data["email"], Candidate.id != candidate_id).first()
        if existing:
            raise HTTPException(status_code=400, detail="Email already registered")
    
    for key, value in update_data.items():
        setattr(db_candidate, key, value)
        if key in ["name", "skills", "resume_text", "experience_years", "location"]:
            needs_re_embedding = True

    if needs_re_embedding:
        embedding_service = EmbeddingService()
        try:
            db_candidate.embedding = embedding_service.generate_candidate_embedding(db_candidate)
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Failed to generate embedding: {e}")

    db.commit()
    db.refresh(db_candidate)
    return db_candidate

@router.delete("/{candidate_id}")
def delete_candidate(candidate_id: UUID, db: Session = Depends(get_db)):
    db_candidate = db.query(Candidate).filter(Candidate.id == candidate_id).first()
    if not db_candidate:
        raise HTTPException(status_code=404, detail="Candidate not found")
    
    db.delete(db_candidate)
    db.commit()
    return {"message": "Candidate deleted"}
