import sys
import codecs

# Reconfigure stdout/stderr to support unicode emojis on Windows
if sys.stdout.encoding != 'utf-8':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
        sys.stderr.reconfigure(encoding='utf-8')
    except AttributeError:
        # Fallback if reconfigure is not available
        sys.stdout = codecs.getwriter("utf-8")(sys.stdout.detach())
        sys.stderr = codecs.getwriter("utf-8")(sys.stderr.detach())

import pytest
import httpx
from fastapi.testclient import TestClient
from main import app
from app.database import SessionLocal, engine, get_db
from app.models.job import Job
from app.models.candidate import Candidate
from app.services.embedding_service import EmbeddingService
import json
import time
from datetime import datetime
from uuid import uuid4, UUID
from colorama import init, Fore, Style  # for colorful output

# Initialize colorama
init(autoreset=True)

# Global clients and services
client = TestClient(app)
embedding_service = EmbeddingService()

# Test results tracker
test_results = {
    "total": 0,
    "passed": 0,
    "failed": 0,
    "successful_tests": [],
    "failed_tests": [],
    "timestamp": datetime.now().isoformat()
}

# Track test start times for precise timing
start_times = {}

def record_result(test_name: str, passed: bool, error_message: str = None, response_time: float = None):
    """Record test result"""
    test_results["total"] += 1
    if passed:
        test_results["passed"] += 1
        test_results["successful_tests"].append({
            "name": test_name,
            "response_time": response_time
        })
        print(f"{Fore.GREEN}✓ PASS{Style.RESET_ALL} {test_name} ({response_time*1000:.1f}ms)")
    else:
        test_results["failed"] += 1
        test_results["failed_tests"].append({
            "name": test_name,
            "error": error_message
        })
        print(f"{Fore.RED}✗ FAIL{Style.RESET_ALL} {test_name}")
        if error_message:
            print(f"  Error: {error_message}")

# Check DB connectivity
db_connected = False
try:
    with engine.connect() as conn:
        db_connected = True
except Exception as e:
    print(f"\n{Fore.YELLOW}⚠️ WARNING: Database not connected. Details: {e}{Style.RESET_ALL}\n")

db_required = pytest.mark.skipif(not db_connected, reason="Database connection not available")

@pytest.fixture(scope="function")
def test_db():
    """Create a transactional database session for each test, rolling back changes at the end."""
    if not db_connected:
        pytest.skip("Database not connected")
        
    connection = engine.connect()
    transaction = connection.begin()
    db = SessionLocal(bind=connection)
    
    # Override FastAPI's get_db dependency to use this same transactional session
    def _override_get_db():
        try:
            yield db
        finally:
            pass
            
    app.dependency_overrides[get_db] = _override_get_db
    
    yield db
    
    # Teardown: close session, rollback all changes, close connection, and restore dependency
    db.close()
    transaction.rollback()
    connection.close()
    app.dependency_overrides.pop(get_db, None)

@pytest.fixture(autouse=True)
def track_time(request):
    """Measure exact execution time for each test case"""
    test_name = request.node.name
    start_times[test_name] = time.perf_counter()
    print(f"{Fore.CYAN}Running {test_name}...{Style.RESET_ALL}")
    yield

@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    """Intercept pytest results to update our custom reporting"""
    outcome = yield
    report = outcome.get_result()
    
    # Capture results only during the actual test 'call' phase
    if report.when == "call":
        test_name = item.name
        passed = report.passed
        error_message = None
        
        start_time = start_times.get(test_name, time.perf_counter())
        elapsed = time.perf_counter() - start_time
        
        if not passed:
            if report.longrepr:
                error_message = str(report.longrepr)
            else:
                error_message = "Test assertion failed"
                
        record_result(test_name, passed, error_message, elapsed)


# ==============================================================================
# SECTION 1: Health Check (1 test)
# ==============================================================================

def test_health_endpoint():
    """test_health_endpoint: GET /health returns {'status': 'ok'}"""
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"


# ==============================================================================
# SECTION 2: Job CRUD Operations (10 tests)
# ==============================================================================

@db_required
def test_create_job(test_db):
    """test_create_job: POST /jobs creates job with all fields"""
    payload = {
        "title": "Senior Python Backend Developer",
        "description": "We are seeking a senior Python developer expert in FastAPI, PostgreSQL and pgvector for AI-powered recommendation systems.",
        "company_name": "Antigravity Corp",
        "skills": ["Python", "FastAPI", "PostgreSQL", "pgvector"],
        "location": "Mumbai",
        "salary_min": 120000,
        "salary_max": 180000,
        "experience_level": "senior"
    }
    response = client.post("/jobs", json=payload)
    assert response.status_code == 201
    data = response.json()
    assert "id" in data
    assert data["title"] == payload["title"]
    assert data["company_name"] == payload["company_name"]
    assert data["location"] == payload["location"]
    assert data["salary_min"] == payload["salary_min"]
    assert data["salary_max"] == payload["salary_max"]
    assert data["experience_level"] == payload["experience_level"]
    assert data["skills"] == payload["skills"]
    
    # Retrieve from DB and check embedding dimension
    db_job = test_db.query(Job).filter(Job.id == data["id"]).first()
    assert db_job is not None
    assert db_job.embedding is not None
    assert len(db_job.embedding) == 384

@db_required
def test_create_job_minimal(test_db):
    """test_create_job_minimal: POST /jobs with minimum required fields"""
    payload = {
        "title": "Junior Developer",
        "description": "Entry level programming job.",
        "company_name": "Startup Inc"
    }
    response = client.post("/jobs", json=payload)
    assert response.status_code == 201
    data = response.json()
    assert "id" in data
    assert data["title"] == payload["title"]
    assert data["company_name"] == payload["company_name"]
    # Check default fields
    assert data["skills"] == []
    assert data["experience_level"] == "mid"
    assert data["location"] is None

@db_required
def test_get_job(test_db):
    """test_get_job: GET /jobs/{id} returns correct job"""
    # First create a job
    job = Job(
        title="Frontend Architect",
        description="React and TypeScript expert.",
        skills=["React", "TypeScript"],
        company_name="Design Studio",
        location="Pune",
        experience_level="senior"
    )
    test_db.add(job)
    test_db.commit()
    
    response = client.get(f"/jobs/{job.id}")
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == str(job.id)
    assert data["title"] == "Frontend Architect"

@db_required
def test_get_job_not_found(test_db):
    """test_get_job_not_found: GET /jobs/{invalid-id} returns 404"""
    fake_id = str(uuid4())
    response = client.get(f"/jobs/{fake_id}")
    assert response.status_code == 404
    assert "not found" in response.json()["message"].lower()

@db_required
def test_update_job(test_db):
    """test_update_job: PUT /jobs/{id} updates job, regenerates embedding"""
    # Create job
    job = Job(
        title="AI Engineer",
        description="Machine Learning researcher.",
        skills=["PyTorch", "NLP"],
        company_name="DeepMind Replica"
    )
    job.embedding = embedding_service.generate_job_embedding(job)
    test_db.add(job)
    test_db.commit()
    original_embedding = list(job.embedding)
    
    # Update title and description to trigger re-embedding
    update_payload = {
        "title": "Quantum AI Lead",
        "description": "Seeking an expert in Quantum Machine Learning algorithms and neural nets.",
        "skills": ["Quantum Computing", "PyTorch", "TensorFlow"]
    }
    response = client.put(f"/jobs/{job.id}", json=update_payload)
    assert response.status_code == 200
    data = response.json()
    assert data["title"] == "Quantum AI Lead"
    assert "Quantum Computing" in data["skills"]
    
    # Fetch from DB and check that embedding changed
    test_db.refresh(job)
    new_embedding = list(job.embedding)
    assert original_embedding != new_embedding
    assert len(new_embedding) == 384

@db_required
def test_delete_job(test_db):
    """test_delete_job: DELETE /jobs/{id} deletes job, returns success"""
    job = Job(
        title="Temp Job",
        description="To be deleted.",
        company_name="Temp Corp"
    )
    test_db.add(job)
    test_db.commit()
    
    delete_response = client.delete(f"/jobs/{job.id}")
    assert delete_response.status_code == 200
    assert delete_response.json() == {"message": "Job deleted"}
    
    # Verify it is no longer available
    get_response = client.get(f"/jobs/{job.id}")
    assert get_response.status_code == 404

@db_required
def test_list_jobs_pagination(test_db):
    """test_list_jobs_pagination: GET /jobs?page=1&limit=5 returns 5 jobs"""
    # Insert 6 jobs
    for i in range(6):
        job = Job(
            title=f"Paginated Job {i}",
            description="Pagination test job.",
            company_name=f"Paginated Co {i}"
        )
        test_db.add(job)
    test_db.commit()
    
    response = client.get("/jobs?page=1&limit=5")
    assert response.status_code == 200
    data = response.json()
    assert "jobs" in data
    assert len(data["jobs"]) == 5
    assert data["total"] >= 6
    assert data["page"] == 1
    assert data["limit"] == 5
    assert data["total_pages"] >= 2

@db_required
def test_filter_jobs_by_skills(test_db):
    """test_filter_jobs_by_skills: GET /jobs?skills=Python returns only Python jobs"""
    job1 = Job(
        title="Python Specialist",
        description="FastAPI wizard.",
        skills=["Python", "FastAPI"],
        company_name="PyCorp"
    )
    job2 = Job(
        title="Java Dev",
        description="Spring Boot expert.",
        skills=["Java", "Spring"],
        company_name="JavaCorp"
    )
    test_db.add_all([job1, job2])
    test_db.commit()
    
    response = client.get("/jobs?skills=Python")
    assert response.status_code == 200
    data = response.json()
    job_titles = [j["title"] for j in data["jobs"]]
    assert "Python Specialist" in job_titles
    assert "Java Dev" not in job_titles

@db_required
def test_filter_jobs_by_location(test_db):
    """test_filter_jobs_by_location: GET /jobs?location=Mumbai returns Mumbai jobs"""
    job1 = Job(
        title="Mumbai Dev",
        description="Local developer.",
        company_name="Local Co",
        location="Mumbai"
    )
    job2 = Job(
        title="Pune Dev",
        description="Local developer.",
        company_name="Local Co",
        location="Pune"
    )
    test_db.add_all([job1, job2])
    test_db.commit()
    
    response = client.get("/jobs?location=Mumbai")
    assert response.status_code == 200
    data = response.json()
    locations = [j["location"] for j in data["jobs"]]
    assert "Mumbai" in locations
    assert "Pune" not in locations

@db_required
def test_filter_jobs_by_experience(test_db):
    """test_filter_jobs_by_experience: GET /jobs?experience_level=senior returns senior jobs"""
    job1 = Job(
        title="Lead Dev",
        description="High level architecture.",
        company_name="Enterprise Ltd",
        experience_level="senior"
    )
    job2 = Job(
        title="Intern Dev",
        description="Entry level tasks.",
        company_name="Enterprise Ltd",
        experience_level="junior"
    )
    test_db.add_all([job1, job2])
    test_db.commit()
    
    response = client.get("/jobs?experience_level=senior")
    assert response.status_code == 200
    data = response.json()
    levels = [j["experience_level"] for j in data["jobs"]]
    assert "senior" in levels
    assert "junior" not in levels


# ==============================================================================
# SECTION 3: Candidate CRUD Operations (10 tests)
# ==============================================================================

@db_required
def test_create_candidate(test_db):
    """test_create_candidate: POST /candidates creates candidate with all fields"""
    email = f"candidate_{uuid4().hex[:8]}@example.com"
    payload = {
        "name": "Jane Smith",
        "email": email,
        "skills": ["Python", "Docker", "AWS", "FastAPI"],
        "experience_years": 5,
        "resume_text": "Highly accomplished Software Engineer with 5 years experience in Python, AWS deployment and FastAPI REST APIs.",
        "location": "Mumbai",
        "phone": "+91-9999999999"
    }
    response = client.post("/candidates", json=payload)
    assert response.status_code == 201
    data = response.json()
    assert "id" in data
    assert data["name"] == payload["name"]
    assert data["email"] == payload["email"]
    assert data["skills"] == payload["skills"]
    assert data["experience_years"] == payload["experience_years"]
    assert data["resume_text"] == payload["resume_text"]
    assert data["location"] == payload["location"]
    assert data["phone"] == payload["phone"]
    
    # Retrieve from DB and check embedding dimension
    db_cand = test_db.query(Candidate).filter(Candidate.id == data["id"]).first()
    assert db_cand is not None
    assert db_cand.embedding is not None
    assert len(db_cand.embedding) == 384

@db_required
def test_create_candidate_minimal(test_db):
    """test_create_candidate_minimal: POST /candidates with minimum fields"""
    payload = {
        "name": "Bob Junior",
        "resume_text": "Entry-level developer looking for internship."
    }
    response = client.post("/candidates", json=payload)
    assert response.status_code == 201
    data = response.json()
    assert "id" in data
    assert data["name"] == payload["name"]
    assert data["resume_text"] == payload["resume_text"]
    # Check default values
    assert data["skills"] == []
    assert data["experience_years"] == 0
    assert data["email"] is None

@db_required
def test_get_candidate(test_db):
    """test_get_candidate: GET /candidates/{id} returns correct candidate"""
    candidate = Candidate(
        name="Charlie Brown",
        email=f"charlie_{uuid4().hex[:8]}@example.com",
        skills=["Go", "Kubernetes"],
        experience_years=3,
        resume_text="Go systems developer with 3 years of Kubernetes experience."
    )
    test_db.add(candidate)
    test_db.commit()
    
    response = client.get(f"/candidates/{candidate.id}")
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == str(candidate.id)
    assert data["name"] == "Charlie Brown"

@db_required
def test_get_candidate_not_found(test_db):
    """test_get_candidate_not_found: GET /candidates/{invalid-id} returns 404"""
    fake_id = str(uuid4())
    response = client.get(f"/candidates/{fake_id}")
    assert response.status_code == 404
    data = response.json()
    assert "not found" in data["message"].lower()

@db_required
def test_update_candidate(test_db):
    """test_update_candidate: PUT /candidates/{id} updates candidate, regenerates embedding"""
    email = f"original_{uuid4().hex[:8]}@example.com"
    cand = Candidate(
        name="Developer One",
        email=email,
        skills=["React"],
        experience_years=2,
        resume_text="Front-end developer working with React UI library."
    )
    cand.embedding = embedding_service.generate_candidate_embedding(cand)
    test_db.add(cand)
    test_db.commit()
    original_embedding = list(cand.embedding)
    
    update_payload = {
        "name": "Developer Pro",
        "resume_text": "Senior frontend architect with deep React, Vue, Webpack and browser optimization expert skills.",
        "skills": ["React", "Vue", "Webpack"]
    }
    response = client.put(f"/candidates/{cand.id}", json=update_payload)
    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "Developer Pro"
    assert "Webpack" in data["skills"]
    
    # Fetch from DB and check that embedding changed
    test_db.refresh(cand)
    new_embedding = list(cand.embedding)
    assert original_embedding != new_embedding
    assert len(new_embedding) == 384

@db_required
def test_delete_candidate(test_db):
    """test_delete_candidate: DELETE /candidates/{id} deletes candidate"""
    cand = Candidate(
        name="Temp Cand",
        resume_text="To be deleted soon."
    )
    test_db.add(cand)
    test_db.commit()
    
    delete_response = client.delete(f"/candidates/{cand.id}")
    assert delete_response.status_code == 200
    assert delete_response.json() == {"message": "Candidate deleted"}
    
    get_response = client.get(f"/candidates/{cand.id}")
    assert get_response.status_code == 404

@db_required
def test_list_candidates_pagination(test_db):
    """test_list_candidates_pagination: GET /candidates?page=1&limit=5"""
    for i in range(6):
        cand = Candidate(
            name=f"Paginated Cand {i}",
            email=f"paginated_{uuid4().hex[:8]}_{i}@example.com",
            resume_text="Testing pagination."
        )
        test_db.add(cand)
    test_db.commit()
    
    response = client.get("/candidates?page=1&limit=5")
    assert response.status_code == 200
    data = response.json()
    assert "candidates" in data
    assert len(data["candidates"]) == 5
    assert data["total"] >= 6
    assert data["page"] == 1
    assert data["limit"] == 5

@db_required
def test_filter_candidates_by_skills(test_db):
    """test_filter_candidates_by_skills: GET /candidates?skills=Python"""
    cand1 = Candidate(
        name="Python Wizard",
        email=f"wizard_{uuid4().hex[:8]}@example.com",
        skills=["Python"],
        resume_text="Deep learning compiler dev."
    )
    cand2 = Candidate(
        name="Rubyist",
        email=f"ruby_{uuid4().hex[:8]}@example.com",
        skills=["Ruby"],
        resume_text="Rails backend engineer."
    )
    test_db.add_all([cand1, cand2])
    test_db.commit()
    
    response = client.get("/candidates?skills=Python")
    assert response.status_code == 200
    data = response.json()
    names = [c["name"] for c in data["candidates"]]
    assert "Python Wizard" in names
    assert "Rubyist" not in names

@db_required
def test_filter_candidates_by_experience(test_db):
    """test_filter_candidates_by_experience: GET /candidates?experience_years=3"""
    cand1 = Candidate(
        name="Vet",
        email=f"vet_{uuid4().hex[:8]}@example.com",
        experience_years=5,
        resume_text="Five years experience."
    )
    cand2 = Candidate(
        name="Fresh",
        email=f"fresh_{uuid4().hex[:8]}@example.com",
        experience_years=1,
        resume_text="One year experience."
    )
    test_db.add_all([cand1, cand2])
    test_db.commit()
    
    response = client.get("/candidates?experience_years=3")
    assert response.status_code == 200
    data = response.json()
    names = [c["name"] for c in data["candidates"]]
    assert "Vet" in names
    assert "Fresh" not in names

@db_required
def test_unique_email_validation(test_db):
    """test_unique_email_validation: POST /candidates with duplicate email returns 400"""
    email = f"duplicate_{uuid4().hex[:8]}@example.com"
    payload1 = {
        "name": "First User",
        "email": email,
        "resume_text": "Some resume data"
    }
    res1 = client.post("/candidates", json=payload1)
    assert res1.status_code == 201
    
    # Try creating with duplicate email
    payload2 = {
        "name": "Second User",
        "email": email,
        "resume_text": "Different resume data"
    }
    res2 = client.post("/candidates", json=payload2)
    assert res2.status_code == 400
    assert "email already registered" in res2.json()["message"].lower()


# ==============================================================================
# SECTION 4: AI Matching Features (5 tests)
# ==============================================================================

@db_required
def test_get_candidate_recommendations(test_db):
    """test_get_candidate_recommendations: GET /candidates/{id}/recommendations returns ranked jobs"""
    # Create candidate
    cand = Candidate(
        name="Data Scientist",
        email=f"ds_{uuid4().hex[:8]}@example.com",
        skills=["Python", "TensorFlow", "Pandas"],
        resume_text="Highly skilled ML practitioner specializing in TensorFlow, Scikit-learn, and Pandas for predictive analytics."
    )
    cand.embedding = embedding_service.generate_candidate_embedding(cand)
    test_db.add(cand)
    
    # Create jobs
    job1 = Job(
        title="ML Engineer",
        description="Develop deep learning models using Python and TensorFlow.",
        skills=["Python", "TensorFlow"],
        company_name="AI Research Lab"
    )
    job1.embedding = embedding_service.generate_job_embedding(job1)
    
    job2 = Job(
        title="Marketing Executive",
        description="Lead offline promotional campaigns and social media marketing strategy.",
        skills=["Marketing", "SEO"],
        company_name="Growth Agency"
    )
    job2.embedding = embedding_service.generate_job_embedding(job2)
    
    test_db.add_all([job1, job2])
    test_db.commit()
    
    response = client.get(f"/candidates/{cand.id}/recommendations")
    assert response.status_code == 200
    data = response.json()
    
    assert data["candidate_id"] == str(cand.id)
    recs = data["recommendations"]
    assert len(recs) >= 2
    
    # Validate match score ranges (0.0 to 1.0) and sorting (descending)
    scores = [r["match_score"] for r in recs]
    for s in scores:
        assert 0.0 <= s <= 1.0
    
    assert scores == sorted(scores, reverse=True)
    
    # ML Engineer should be in recommendations with high match score
    ml_engineer_item = next((r for r in recs if r["job"]["title"] == "ML Engineer"), None)
    assert ml_engineer_item is not None, "ML Engineer job should be in recommendations"
    assert ml_engineer_item["match_score"] > 0.6

@db_required
def test_get_job_candidates(test_db):
    """test_get_job_candidates: GET /jobs/{id}/candidates returns ranked candidates"""
    # Create Job
    job = Job(
        title="React Developer",
        description="Looking for Web Developers with core skills in ReactJS, TypeScript and Redux.",
        skills=["React", "TypeScript", "Redux"],
        company_name="Webtech"
    )
    job.embedding = embedding_service.generate_job_embedding(job)
    test_db.add(job)
    
    # Create Candidates
    c1 = Candidate(
        name="Front-end Engineer",
        email=f"fe_{uuid4().hex[:8]}@example.com",
        skills=["React", "TypeScript"],
        resume_text="Front-end developer working with React, Redux Toolkit and TypeScript modules."
    )
    c1.embedding = embedding_service.generate_candidate_embedding(c1)
    
    c2 = Candidate(
        name="Embedded Systems coder",
        email=f"embed_{uuid4().hex[:8]}@example.com",
        skills=["C++", "RTOS"],
        resume_text="Firmware engineer working on Microcontrollers and RTOS scheduling in C++."
    )
    c2.embedding = embedding_service.generate_candidate_embedding(c2)
    
    test_db.add_all([c1, c2])
    test_db.commit()
    
    response = client.get(f"/jobs/{job.id}/candidates")
    assert response.status_code == 200
    data = response.json()
    
    assert data["job_id"] == str(job.id)
    cand_recs = data["candidates"]
    assert len(cand_recs) >= 2
    
    scores = [c["match_score"] for c in cand_recs]
    for s in scores:
         assert 0.0 <= s <= 1.0
    assert scores == sorted(scores, reverse=True)
    
    # Front-end Engineer should be in recommendations with high match score
    fe_item = next((c for c in cand_recs if c["candidate"]["name"] == "Front-end Engineer"), None)
    assert fe_item is not None, "Front-end Engineer should be in candidates list"
    assert fe_item["match_score"] > 0.6

@db_required
def test_match_analyze_excellent(test_db):
    """test_match_analyze_excellent: POST /match/analyze with excellent match (score > 0.8)"""
    job = Job(
        title="Senior FastAPI Backend Developer",
        description="Seeking an expert Python engineer focusing on FastAPI REST microservices, SQLAlchemy databases, and PostgreSQL query optimizations.",
        skills=["Python", "FastAPI", "SQLAlchemy", "PostgreSQL"],
        company_name="Tech Leaders"
    )
    job.embedding = embedding_service.generate_job_embedding(job)
    
    cand = Candidate(
        name="Alex PyExpert",
        email=f"alex_{uuid4().hex[:8]}@example.com",
        skills=["Python", "FastAPI", "SQLAlchemy", "PostgreSQL"],
        resume_text="Alex is a Senior Python Backend Developer with 7 years of experience. Expert in designing high-throughput FastAPI microservices, optimizing SQLAlchemy ORM queries, and deploying PostgreSQL databases."
    )
    cand.embedding = embedding_service.generate_candidate_embedding(cand)
    
    test_db.add_all([job, cand])
    test_db.commit()
    
    payload = {
        "job_id": str(job.id),
        "candidate_id": str(cand.id)
    }
    response = client.post("/match/analyze", json=payload)
    assert response.status_code == 200
    data = response.json()
    
    assert data["interpretation"] == "Excellent match"
    assert data["match_score"] > 0.8

@db_required
def test_match_analyze_good(test_db):
    """test_match_analyze_good: POST /match/analyze with good match (score > 0.6)"""
    job = Job(
        title="DevOps Deployment Specialist",
        description="Seeking professionals skilled in Linux, Docker containerization, Kubernetes orchestration, and AWS cloud management.",
        skills=["Docker", "Kubernetes", "AWS"],
        company_name="Cloud Solutions"
    )
    job.embedding = embedding_service.generate_job_embedding(job)
    
    cand = Candidate(
        name="Sarah CloudDev",
        email=f"sarah_{uuid4().hex[:8]}@example.com",
        skills=["Docker", "Linux"],
        resume_text="Software engineer with strong experience in Docker containers, local development environments, Linux server management, and basic Jenkins CI/CD pipelines."
    )
    cand.embedding = embedding_service.generate_candidate_embedding(cand)
    
    test_db.add_all([job, cand])
    test_db.commit()
    
    payload = {
        "job_id": str(job.id),
        "candidate_id": str(cand.id)
    }
    response = client.post("/match/analyze", json=payload)
    assert response.status_code == 200
    data = response.json()
    
    assert data["interpretation"] == "Good match"
    assert 0.6 < data["match_score"] <= 0.8

@db_required
def test_match_analyze_poor(test_db):
    """test_match_analyze_poor: POST /match/analyze with poor match (score < 0.4)"""
    job = Job(
        title="Finance Portfolio Analyst",
        description="Perform corporate financial audit, risk management assessment, stock portfolio reviews, and investment analysis.",
        skills=["Finance", "Accounting", "Risk Management"],
        company_name="Capital Invest"
    )
    job.embedding = embedding_service.generate_job_embedding(job)
    
    cand = Candidate(
        name="Emma Biotech",
        email=f"emma_{uuid4().hex[:8]}@example.com",
        skills=["Biology", "Laboratory", "Chemistry"],
        resume_text="Laboratory research chemist with extensive knowledge of DNA extraction, micro-pipetting, bio-chemical reactions, and hospital lab protocols."
    )
    cand.embedding = embedding_service.generate_candidate_embedding(cand)
    
    test_db.add_all([job, cand])
    test_db.commit()
    
    payload = {
        "job_id": str(job.id),
        "candidate_id": str(cand.id)
    }
    response = client.post("/match/analyze", json=payload)
    assert response.status_code == 200
    data = response.json()
    
    assert data["interpretation"] == "Poor match"
    assert data["match_score"] < 0.4


# ==============================================================================
# SECTION 5: End-to-End Scenarios (3 tests)
# ==============================================================================

@db_required
def test_full_candidate_job_matching_flow(test_db):
    """test_full_candidate_job_matching_flow: End-to-end matching verification"""
    # 1. Create candidate "Test Candidate" with skills ["Python", "FastAPI"]
    email = f"testcand_{uuid4().hex[:8]}@example.com"
    candidate_payload = {
        "name": "Test Candidate",
        "email": email,
        "skills": ["Python", "FastAPI"],
        "experience_years": 3,
        "resume_text": "Experienced Python Backend Developer proficient in creating microservices with FastAPI frameworks."
    }
    cand_res = client.post("/candidates", json=candidate_payload)
    assert cand_res.status_code == 201
    cand_id = cand_res.json()["id"]
    
    # 2. Create job "Python Developer" with skills ["Python", "FastAPI"]
    job_payload = {
        "title": "Python Developer",
        "description": "Looking for a Software Engineer to develop microservices in Python utilizing the FastAPI web framework.",
        "skills": ["Python", "FastAPI"],
        "company_name": "Modern Stack Co"
    }
    job_res = client.post("/jobs", json=job_payload)
    assert job_res.status_code == 201
    job_id = job_res.json()["id"]
    
    # 3. Get recommendations for candidate
    rec_res = client.get(f"/candidates/{cand_id}/recommendations")
    assert rec_res.status_code == 200
    rec_data = rec_res.json()
    
    # 4. Verify job appears in top 3 with score > 0.7
    recommendations = rec_data["recommendations"]
    top_3_jobs = [r["job"]["id"] for r in recommendations[:3]]
    assert job_id in top_3_jobs
    
    matched_job_item = next(r for r in recommendations if r["job"]["id"] == job_id)
    assert matched_job_item["match_score"] > 0.7

@db_required
def test_full_job_candidate_matching_flow(test_db):
    """test_full_job_candidate_matching_flow: End-to-end job matching verification"""
    # 1. Create job "ML Engineer" with skills ["Python", "ML", "TensorFlow"]
    job_payload = {
        "title": "ML Engineer",
        "description": "Designing Deep Learning algorithms, machine learning pipelines, and TensorFlow models in Python.",
        "skills": ["Python", "ML", "TensorFlow"],
        "company_name": "Google Brain Replica"
    }
    job_res = client.post("/jobs", json=job_payload)
    assert job_res.status_code == 201
    job_id = job_res.json()["id"]
    
    # 2. Create candidate "ML Expert" with skills ["Python", "ML", "Deep Learning"]
    email = f"mlexpert_{uuid4().hex[:8]}@example.com"
    cand_payload = {
        "name": "ML Expert",
        "email": email,
        "skills": ["Python", "ML", "Deep Learning"],
        "experience_years": 4,
        "resume_text": "Passionate Machine Learning practitioner with deep expertise in Python, Deep Learning neural nets, and TensorFlow frameworks."
    }
    cand_res = client.post("/candidates", json=cand_payload)
    assert cand_res.status_code == 201
    cand_id = cand_res.json()["id"]
    
    # 3. Get candidates for job
    matching_res = client.get(f"/jobs/{job_id}/candidates")
    assert matching_res.status_code == 200
    matching_data = matching_res.json()
    
    # 4. Verify candidate appears in top 3 with score > 0.6
    candidates_list = matching_data["candidates"]
    top_3_cands = [c["candidate"]["id"] for c in candidates_list[:3]]
    assert cand_id in top_3_cands
    
    matched_cand_item = next(c for c in candidates_list if c["candidate"]["id"] == cand_id)
    assert matched_cand_item["match_score"] > 0.6

@db_required
def test_embedding_auto_generation(test_db):
    """test_embedding_auto_generation: check auto embedding on creation and updates"""
    # 1. Create job (this will auto-generate the embedding internally in router)
    payload = {
        "title": "Data Wrangler",
        "description": "Seeking data cleaner using pandas.",
        "company_name": "Data Wrangler Co"
    }
    response = client.post("/jobs", json=payload)
    assert response.status_code == 201
    data = response.json()
    job_id = data["id"]
    
    # 2. Verify embedding was auto-generated (length = 384)
    db_job = test_db.query(Job).filter(Job.id == job_id).first()
    assert db_job.embedding is not None
    original_embedding = list(db_job.embedding)
    assert len(original_embedding) == 384
    
    # 3. Update job description
    update_payload = {
        "description": "Advanced data wrangler leading large team, processing petabytes of tabular data via Dask, Spark, and optimized pandas."
    }
    update_res = client.put(f"/jobs/{job_id}", json=update_payload)
    assert update_res.status_code == 200
    
    # 4. Verify embedding changed (different from original)
    test_db.refresh(db_job)
    new_embedding = list(db_job.embedding)
    assert original_embedding != new_embedding
    assert len(new_embedding) == 384


# ==============================================================================
# REPORT GENERATION & SUMMARY WRITERS
# ==============================================================================

def save_json_report():
    """Save test suite results to JSON file"""
    with open("test_report.json", "w") as f:
        json.dump(test_results, f, indent=2)
    print(f"\n{Fore.CYAN}Report saved to test_report.json{Style.RESET_ALL}")

def save_html_report():
    """Save beautiful, fully premium and responsive HTML report"""
    success_rate = (test_results['passed'] / test_results['total'] * 100) if test_results['total'] > 0 else 0
    
    # Color cards and styles
    passed_cards = "".join([
        f"""
        <div class="test-item pass">
            <div class="test-header">
                <span class="test-badge pass-badge">PASS</span>
                <span class="test-name">{test["name"]}</span>
                <span class="response-time">⏱️ {test.get("response_time", 0)*1000:.1f}ms</span>
            </div>
        </div>
        """ for test in test_results['successful_tests']
    ])
    
    failed_cards = "".join([
        f"""
        <div class="test-item fail">
            <div class="test-header" onclick="toggleDetails('{test["name"]}')">
                <span class="test-badge fail-badge">FAIL</span>
                <span class="test-name">{test["name"]}</span>
                <span class="details-toggle">View Details ▾</span>
            </div>
            <div id="{test["name"]}-details" class="error-container">
                <pre>{test["error"]}</pre>
            </div>
        </div>
        """ for test in test_results['failed_tests']
    ])

    html_content = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>JobATS API Test Report</title>
    <link href="https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;600;700&family=JetBrains+Mono:wght@400;700&display=swap" rel="stylesheet">
    <style>
        :root {{
            --bg: #090b11;
            --surface: #121620;
            --surface-accent: #1e2535;
            --primary: #6366f1;
            --primary-gradient: linear-gradient(135deg, #6366f1 0%, #a855f7 100%);
            --success: #10b981;
            --success-glow: rgba(16, 185, 129, 0.15);
            --fail: #ef4444;
            --fail-glow: rgba(239, 68, 68, 0.15);
            --text: #f3f4f6;
            --text-muted: #9ca3af;
            --border: rgba(255, 255, 255, 0.08);
        }}
        
        * {{ box-sizing: border-box; margin: 0; padding: 0; }}
        body {{
            font-family: 'Outfit', sans-serif;
            background: var(--bg);
            color: var(--text);
            padding: 40px 20px;
            line-height: 1.6;
        }}
        
        .container {{
            max-width: 1100px;
            margin: 0 auto;
        }}
        
        header {{
            background: var(--primary-gradient);
            padding: 40px;
            border-radius: 20px;
            box-shadow: 0 10px 30px rgba(99, 102, 241, 0.2);
            margin-bottom: 30px;
            position: relative;
            overflow: hidden;
        }}
        header::after {{
            content: '';
            position: absolute;
            top: -50%; right: -20%;
            width: 300px; height: 300px;
            background: rgba(255,255,255,0.1);
            border-radius: 50%;
            filter: blur(50px);
        }}
        header h1 {{
            font-size: 2.2rem;
            font-weight: 700;
            letter-spacing: -0.5px;
            margin-bottom: 5px;
        }}
        header p {{
            font-size: 1rem;
            color: rgba(255, 255, 255, 0.8);
            font-weight: 300;
        }}
        
        .summary {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(220px, 1fr));
            gap: 20px;
            margin-bottom: 40px;
        }}
        .card {{
            background: var(--surface);
            padding: 30px 20px;
            border-radius: 16px;
            border: 1px solid var(--border);
            text-align: center;
            box-shadow: 0 4px 20px rgba(0,0,0,0.15);
            transition: transform 0.2s ease;
        }}
        .card:hover {{
            transform: translateY(-4px);
        }}
        .card h3 {{
            font-size: 2.8rem;
            font-weight: 700;
            line-height: 1.1;
            margin-bottom: 5px;
        }}
        .card p {{
            font-size: 0.9rem;
            color: var(--text-muted);
            text-transform: uppercase;
            letter-spacing: 1px;
            font-weight: 600;
        }}
        .card.total-card h3 {{ color: #a855f7; }}
        .card.passed-card h3 {{ color: var(--success); }}
        .card.failed-card h3 {{ color: var(--fail); }}
        .card.rate-card h3 {{ color: #3b82f6; }}
        
        .section-title {{
            font-size: 1.5rem;
            font-weight: 600;
            margin: 35px 0 15px 0;
            color: var(--text);
            border-left: 4px solid var(--primary);
            padding-left: 12px;
        }}
        
        .test-list {{
            display: flex;
            flex-direction: column;
            gap: 12px;
        }}
        .test-item {{
            background: var(--surface);
            border-radius: 12px;
            border: 1px solid var(--border);
            padding: 16px 20px;
            box-shadow: 0 2px 10px rgba(0,0,0,0.1);
        }}
        .test-item.pass {{
            border-left: 5px solid var(--success);
            background: linear-gradient(90deg, var(--success-glow) 0%, var(--surface) 10%);
        }}
        .test-item.fail {{
            border-left: 5px solid var(--fail);
            background: linear-gradient(90deg, var(--fail-glow) 0%, var(--surface) 10%);
        }}
        .test-header {{
            display: flex;
            align-items: center;
            justify-content: space-between;
            width: 100%;
        }}
        .test-badge {{
            font-size: 0.75rem;
            font-weight: 700;
            padding: 4px 10px;
            border-radius: 6px;
            text-transform: uppercase;
            letter-spacing: 0.5px;
        }}
        .pass-badge {{
            background: rgba(16, 185, 129, 0.2);
            color: var(--success);
            border: 1px solid rgba(16, 185, 129, 0.3);
        }}
        .fail-badge {{
            background: rgba(239, 68, 68, 0.2);
            color: var(--fail);
            border: 1px solid rgba(239, 68, 68, 0.3);
        }}
        .test-name {{
            font-weight: 600;
            font-size: 1rem;
            flex-grow: 1;
            margin-left: 15px;
            color: #e5e7eb;
        }}
        .response-time {{
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.85rem;
            color: var(--text-muted);
            background: var(--surface-accent);
            padding: 4px 10px;
            border-radius: 6px;
            border: 1px solid var(--border);
        }}
        
        .details-toggle {{
            font-size: 0.85rem;
            color: var(--primary);
            cursor: pointer;
            user-select: none;
            transition: color 0.15s ease;
        }}
        .details-toggle:hover {{
            color: #a855f7;
        }}
        
        .error-container {{
            margin-top: 15px;
            padding: 15px;
            border-radius: 8px;
            background: #090c15;
            border: 1px solid rgba(239, 68, 68, 0.2);
            display: none;
            overflow-x: auto;
        }}
        .error-container pre {{
            font-family: 'JetBrains Mono', monospace;
            font-size: 0.85rem;
            color: #fca5a5;
            white-space: pre-wrap;
        }}
        
        footer {{
            margin-top: 60px;
            padding-top: 30px;
            border-top: 1px solid var(--border);
            text-align: center;
            color: var(--text-muted);
            font-size: 0.85rem;
            font-weight: 300;
        }}
        footer a {{
            color: var(--primary);
            text-decoration: none;
        }}
    </style>
    <script>
        function toggleDetails(id) {{
            const el = document.getElementById(id + '-details');
            if (el.style.display === 'none' || el.style.display === '') {{
                el.style.display = 'block';
            }} else {{
                el.style.display = 'none';
            }}
        }}
    </script>
</head>
<body>
    <div class="container">
        <header>
            <h1>🧪 JobATS API Test Suite</h1>
            <p>Generated: {datetime.fromisoformat(test_results['timestamp']).strftime('%B %d, %Y - %I:%M:%S %p')}</p>
        </header>
        
        <div class="summary">
            <div class="card total-card">
                <h3>{test_results['total']}</h3>
                <p>Total Tests</p>
            </div>
            <div class="card passed-card">
                <h3>{test_results['passed']}</h3>
                <p>Passed</p>
            </div>
            <div class="card failed-card">
                <h3>{test_results['failed']}</h3>
                <p>Failed</p>
            </div>
            <div class="card rate-card">
                <h3>{success_rate:.1f}%</h3>
                <p>Success Rate</p>
            </div>
        </div>
        
        {f'<h2 class="section-title">❌ Failed Tests ({test_results["failed"]})</h2><div class="test-list">{failed_cards}</div>' if test_results["failed"] > 0 else ''}
        
        <h2 class="section-title">✅ Successful Tests ({len(test_results['successful_tests'])})</h2>
        <div class="test-list">
            {passed_cards}
        </div>
        
        <footer>
            <p>JobATS API Test Suite | FastAPI + pytest + httpx TestClient</p>
            <p style="margin-top: 5px;">Created for high-fidelity vector matching validation.</p>
        </footer>
    </div>
</body>
</html>
"""
    with open("test_report.html", "w", encoding="utf-8") as f:
        f.write(html_content)
    print(f"{Fore.CYAN}Report saved to test_report.html{Style.RESET_ALL}")


def pytest_sessionfinish(session, exitstatus):
    """Pytest session finish hook: generate reports and print final summary."""
    save_json_report()
    save_html_report()
    
    # Print summary inside pytest context to ensure non-zero counts
    print(f"\n{Fore.CYAN}{'='*60}{Style.RESET_ALL}")
    print(f"{Fore.CYAN}📊 Test Summary{Style.RESET_ALL}")
    print(f"{Fore.CYAN}{'='*60}{Style.RESET_ALL}")
    print(f"Total Tests:  {test_results['total']}")
    print(f"{Fore.GREEN}Passed:       {test_results['passed']}{Style.RESET_ALL}")
    print(f"{Fore.RED}Failed:       {test_results['failed']}{Style.RESET_ALL}")
    
    if test_results['failed'] == 0:
        print(f"\n{Fore.GREEN}🎉 All tests passed!{Style.RESET_ALL}")
    else:
        print(f"\n{Fore.RED}⚠️ {test_results['failed']} test(s) failed. Check test_report.html for details.{Style.RESET_ALL}")


# ==============================================================================
# ENTRY POINT
# ==============================================================================

if __name__ == "__main__":
    print(f"\n{Fore.CYAN}{'='*60}{Style.RESET_ALL}")
    print(f"{Fore.CYAN}🧪 JobATS API Comprehensive Test Suite{Style.RESET_ALL}")
    print(f"{Fore.CYAN}{'='*60}{Style.RESET_ALL}\n")
    
    # Run pytest on itself
    pytest.main(["-v", __file__, "--tb=short"])
