# JobATS v1 - Capabilities Overview

Welcome to JobATS! This document outlines everything your newly scaffolded Applicant Tracking System (ATS) is currently capable of doing. 

## 🧠 AI Semantic Matching Engine
The core value proposition of JobATS is its AI-powered semantic matching. Instead of simple keyword matching, the system understands the *context* and *meaning* of resumes and job descriptions.

*   **On-the-Fly Embeddings**: Whenever a Job or Candidate is created (or updated), the system automatically passes their text data (skills, descriptions, resumes, experience) through the `all-MiniLM-L6-v2` transformer model.
*   **Vector Storage**: The resulting 384-dimensional vectors are stored efficiently in Supabase using the `pgvector` extension.
*   **Cosine Similarity Matching**: The system calculates the angle between two vectors to determine their similarity, returning a highly accurate `match_score` ranging from `0.0` (no match) to `1.0` (perfect match).

## 🚀 Key Features & Endpoints

### 1. Job Management (`/jobs`)
*   **Create Jobs**: Add new jobs with titles, descriptions, required skills, salary bounds, and experience levels.
*   **List Jobs**: Fetch jobs with built-in pagination (`page`, `limit`).
*   **Filter Jobs**: Filter the job board dynamically by specific `skills` (comma-separated), `location`, or `experience_level`.
*   **Update & Delete**: Modify existing job posts (which automatically regenerates their AI vector) or remove them entirely.

### 2. Candidate Management (`/candidates`)
*   **Create Candidates**: Add candidates with names, emails, raw resume text, skills, and years of experience.
*   **List Candidates**: Fetch candidates with pagination.
*   **Filter Candidates**: Filter your talent pool by `skills`, minimum `experience_years`, and `location`.
*   **Update & Delete**: Modify candidate profiles or remove them. Unique email validation is strictly enforced.

### 3. AI Recommendation Endpoints (`/`)
*   **Find Best Candidates for a Job** (`GET /jobs/{job_id}/candidates`): 
    Provide a Job ID, and the system will scan the entire candidate database, rank them using cosine similarity, and return the top `N` candidates best suited for the role.
*   **Find Best Jobs for a Candidate** (`GET /candidates/{candidate_id}/recommendations`): 
    Provide a Candidate ID, and the system will scan all active jobs, returning a ranked list of roles the candidate should apply for.
*   **Analyze Specific Match** (`POST /match/analyze`): 
    Pass a Job ID and a Candidate ID. The system returns the exact match score alongside a human-readable interpretation (e.g., `"Excellent match"`, `"Good match"`, `"Fair match"`, `"Poor match"`).

## 🛠️ Technology Stack
*   **Framework**: FastAPI (High performance, async-ready, auto-generated Swagger docs)
*   **Database**: PostgreSQL via Supabase
*   **Vector Extension**: `pgvector`
*   **ORM / Migrations**: SQLAlchemy & Alembic
*   **AI Model**: `sentence-transformers` (`all-MiniLM-L6-v2`)
*   **Data Validation**: Pydantic v2

## 🧪 Testing & Data
*   **Seed Data**: The database is currently pre-loaded with 10 realistic tech industry jobs and 10 Indian candidate profiles, all with pre-computed AI embeddings.
*   **Unit Tests**: A comprehensive suite of `pytest` scripts is included in the `tests/` directory to automatically verify all CRUD and matching logic without touching the live database.

---
**Ready to explore?** Start your server with `.\venv\Scripts\uvicorn.exe main:app --reload` and visit `http://localhost:8000/docs` to test these capabilities live!
