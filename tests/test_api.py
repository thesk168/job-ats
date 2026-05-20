import pytest
from httpx import AsyncClient, ASGITransport
from uuid import uuid4
import asyncio

from main import app
from app.database import Base, engine, get_db
from app.services.embedding_service import EmbeddingService

# Mock embedding service to avoid loading sentence-transformers during tests
class MockEmbeddingService:
    def __init__(self):
        self.model = True
        
    def generate_embedding(self, text: str) -> list[float]:
        return [0.1] * 384
        
    def generate_job_embedding(self, job) -> list[float]:
        return [0.1] * 384
        
    def generate_candidate_embedding(self, candidate) -> list[float]:
        return [0.1] * 384

@pytest.fixture(scope="session")
def setup_db():
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)

@pytest.fixture
async def async_client(setup_db, monkeypatch):
    monkeypatch.setattr("app.routers.jobs.EmbeddingService", MockEmbeddingService)
    monkeypatch.setattr("app.routers.candidates.EmbeddingService", MockEmbeddingService)
    monkeypatch.setattr("app.services.matching_service.EmbeddingService", MockEmbeddingService)
    
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        yield client

@pytest.mark.asyncio
async def test_create_job(async_client):
    response = await async_client.post("/jobs", json={
        "title": "Test Job",
        "description": "Test Description",
        "company_name": "Test Co",
        "skills": ["Python", "FastAPI"]
    })
    assert response.status_code == 201
    data = response.json()
    assert data["title"] == "Test Job"
    assert "id" in data

@pytest.mark.asyncio
async def test_list_jobs(async_client):
    response = await async_client.get("/jobs")
    assert response.status_code == 200
    data = response.json()
    assert "jobs" in data
    assert "total" in data

@pytest.mark.asyncio
async def test_get_nonexistent_job_returns_404(async_client):
    fake_id = str(uuid4())
    response = await async_client.get(f"/jobs/{fake_id}")
    assert response.status_code == 404

@pytest.mark.asyncio
async def test_create_candidate(async_client):
    response = await async_client.post("/candidates", json={
        "name": "Test Candidate",
        "email": "test@example.com",
        "resume_text": "Experienced Python developer",
        "skills": ["Python", "FastAPI"]
    })
    assert response.status_code == 201
    data = response.json()
    assert data["name"] == "Test Candidate"
    assert "id" in data

@pytest.mark.asyncio
async def test_get_candidate_recommendations(async_client):
    # Create candidate
    c_res = await async_client.post("/candidates", json={
        "name": "Match Candidate",
        "resume_text": "Looking for Python jobs",
        "skills": ["Python"]
    })
    c_id = c_res.json()["id"]
    
    # Create job
    await async_client.post("/jobs", json={
        "title": "Match Job",
        "description": "We need Python",
        "company_name": "Match Co",
        "skills": ["Python"]
    })
    
    response = await async_client.get(f"/candidates/{c_id}/recommendations")
    assert response.status_code == 200
    data = response.json()
    assert "recommendations" in data
    assert len(data["recommendations"]) > 0
    assert "match_score" in data["recommendations"][0]

@pytest.mark.asyncio
async def test_filter_by_skills(async_client):
    await async_client.post("/jobs", json={
        "title": "Java Job",
        "description": "Java desc",
        "company_name": "Java Co",
        "skills": ["Java"]
    })
    response = await async_client.get("/jobs?skills=Java")
    data = response.json()
    assert len(data["jobs"]) >= 1
    assert "Java" in data["jobs"][-1]["skills"]
