import numpy as np
from sqlalchemy.orm import Session
from fastapi import HTTPException
from uuid import UUID
from app.models.job import Job
from app.models.candidate import Candidate
from app.services.embedding_service import EmbeddingService

class MatchingService:
    def __init__(self, db: Session):
        self.db = db
        self.embedding_service = EmbeddingService()

    def cosine_similarity(self, a: list[float], b: list[float]) -> float:
        a_arr = np.array(a)
        b_arr = np.array(b)
        norm_a = np.linalg.norm(a_arr)
        norm_b = np.linalg.norm(b_arr)
        if norm_a == 0 or norm_b == 0:
            return 0.0
        return float(np.dot(a_arr, b_arr) / (norm_a * norm_b))

    def find_best_jobs_for_candidate(self, candidate_id: UUID, limit: int = 10) -> list[dict]:
        candidate = self.db.query(Candidate).filter(Candidate.id == candidate_id).first()
        if not candidate:
            raise HTTPException(status_code=404, detail="Candidate not found")
        
        if candidate.embedding is None:
            candidate.embedding = self.embedding_service.generate_candidate_embedding(candidate)
            self.db.commit()

        jobs = self.db.query(Job).filter(Job.embedding.isnot(None)).all()
        results = []
        for job in jobs:
            score = self.cosine_similarity(candidate.embedding, job.embedding)
            results.append({
                "job": job,
                "match_score": float(score),
                "rank": 0
            })
        
        results.sort(key=lambda x: x["match_score"], reverse=True)
        results = results[:limit]
        
        for idx, result in enumerate(results):
            result["rank"] = idx + 1
            
        return results

    def find_best_candidates_for_job(self, job_id: UUID, limit: int = 10) -> list[dict]:
        job = self.db.query(Job).filter(Job.id == job_id).first()
        if not job:
            raise HTTPException(status_code=404, detail="Job not found")
            
        if job.embedding is None:
            job.embedding = self.embedding_service.generate_job_embedding(job)
            self.db.commit()

        candidates = self.db.query(Candidate).filter(Candidate.embedding.isnot(None)).all()
        results = []
        for candidate in candidates:
            score = self.cosine_similarity(job.embedding, candidate.embedding)
            results.append({
                "candidate": candidate,
                "match_score": float(score),
                "rank": 0
            })
            
        results.sort(key=lambda x: x["match_score"], reverse=True)
        results = results[:limit]
        
        for idx, result in enumerate(results):
            result["rank"] = idx + 1
            
        return results

    def analyze_match(self, job_id: UUID, candidate_id: UUID) -> dict:
        job = self.db.query(Job).filter(Job.id == job_id).first()
        candidate = self.db.query(Candidate).filter(Candidate.id == candidate_id).first()
        
        if not job:
            raise HTTPException(status_code=404, detail="Job not found")
        if not candidate:
            raise HTTPException(status_code=404, detail="Candidate not found")
            
        if job.embedding is None:
            job.embedding = self.embedding_service.generate_job_embedding(job)
            self.db.commit()
            
        if candidate.embedding is None:
            candidate.embedding = self.embedding_service.generate_candidate_embedding(candidate)
            self.db.commit()
            
        score = self.cosine_similarity(job.embedding, candidate.embedding)
        
        if score > 0.8:
            interpretation = "Excellent match"
        elif score > 0.6:
            interpretation = "Good match"
        elif score > 0.4:
            interpretation = "Fair match"
        else:
            interpretation = "Poor match"
            
        return {
            "job_id": job_id,
            "candidate_id": candidate_id,
            "match_score": float(score),
            "interpretation": interpretation
        }
