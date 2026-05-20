import math
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import Optional, List
from uuid import UUID

from app.database import get_db
from app.models.job import Job
from app.schemas.job import JobCreate, JobUpdate, JobResponse
from app.services.embedding_service import EmbeddingService

router = APIRouter(prefix="/jobs", tags=["Jobs"])

@router.post("", response_model=JobResponse, status_code=201)
def create_job(job: JobCreate, db: Session = Depends(get_db)):
    db_job = Job(**job.model_dump())
    
    # Generate embedding
    embedding_service = EmbeddingService()
    try:
        db_job.embedding = embedding_service.generate_job_embedding(db_job)
    except Exception as e:
        # We can either fail or proceed without embedding; failing is safer for matching
        raise HTTPException(status_code=500, detail=f"Failed to generate embedding: {e}")

    db.add(db_job)
    db.commit()
    db.refresh(db_job)
    return db_job

@router.get("", response_model=dict)
def list_jobs(
    page: int = Query(1, ge=1),
    limit: int = Query(20, ge=1, le=100),
    skills: Optional[str] = Query(None, description="Comma-separated skills to filter by"),
    location: Optional[str] = None,
    experience_level: Optional[str] = None,
    db: Session = Depends(get_db)
):
    query = db.query(Job)

    if skills:
        skill_list = [s.strip() for s in skills.split(',')]
        for skill in skill_list:
            query = query.filter(Job.skills.any(skill))
    
    if location:
        query = query.filter(Job.location.ilike(f"%{location}%"))
        
    if experience_level:
        query = query.filter(Job.experience_level == experience_level)

    total = query.count()
    total_pages = math.ceil(total / limit)
    offset = (page - 1) * limit

    jobs = query.offset(offset).limit(limit).all()

    # Convert to JobResponse so Pydantic can serialize correctly
    from app.schemas.job import JobResponse
    jobs_response = [JobResponse.model_validate(j) for j in jobs]

    return {
        "jobs": jobs_response,
        "total": total,
        "page": page,
        "limit": limit,
        "total_pages": total_pages
    }

@router.get("/{job_id}", response_model=JobResponse)
def get_job(job_id: UUID, db: Session = Depends(get_db)):
    job = db.query(Job).filter(Job.id == job_id).first()
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job

@router.put("/{job_id}", response_model=JobResponse)
def update_job(job_id: UUID, job_update: JobUpdate, db: Session = Depends(get_db)):
    db_job = db.query(Job).filter(Job.id == job_id).first()
    if not db_job:
        raise HTTPException(status_code=404, detail="Job not found")
        
    update_data = job_update.model_dump(exclude_unset=True)
    needs_re_embedding = False
    
    for key, value in update_data.items():
        setattr(db_job, key, value)
        if key in ["title", "description", "skills", "company_name"]:
            needs_re_embedding = True

    if needs_re_embedding:
        embedding_service = EmbeddingService()
        try:
            db_job.embedding = embedding_service.generate_job_embedding(db_job)
        except Exception as e:
            raise HTTPException(status_code=500, detail=f"Failed to generate embedding: {e}")

    db.commit()
    db.refresh(db_job)
    return db_job

@router.delete("/{job_id}")
def delete_job(job_id: UUID, db: Session = Depends(get_db)):
    db_job = db.query(Job).filter(Job.id == job_id).first()
    if not db_job:
        raise HTTPException(status_code=404, detail="Job not found")
    
    db.delete(db_job)
    db.commit()
    return {"message": "Job deleted"}
