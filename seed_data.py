import uuid
from datetime import datetime
from app.database import SessionLocal
from app.models.job import Job
from app.models.candidate import Candidate
from app.services.embedding_service import EmbeddingService

def seed_db():
    db = SessionLocal()
    embedding_service = EmbeddingService()

    jobs_data = [
        {"title": "Senior Python Developer", "company_name": "TechCorp Mumbai", "skills": ["Python", "FastAPI", "PostgreSQL", "Docker"], "location": "Mumbai", "salary_min": 1500000, "salary_max": 2500000, "experience_level": "senior", "description": "Looking for a Senior Python Developer with FastAPI expertise."},
        {"title": "Backend Engineer", "company_name": "StartupXYZ Bangalore", "skills": ["Python", "Django", "REST APIs"], "location": "Bangalore", "salary_min": 1000000, "salary_max": 1800000, "experience_level": "mid", "description": "Backend engineer role using Python and Django."},
        {"title": "Full Stack Developer", "company_name": "WebAgency Delhi", "skills": ["Python", "React", "JavaScript"], "location": "Delhi", "salary_min": 800000, "salary_max": 1500000, "experience_level": "mid", "description": "Full stack developer required for web agency in Delhi."},
        {"title": "ML Engineer", "company_name": "AIStartup Bangalore", "skills": ["Python", "TensorFlow", "ML", "Data Science"], "location": "Bangalore", "salary_min": 2000000, "salary_max": 3500000, "experience_level": "senior", "description": "ML Engineer to work on cutting edge AI models."},
        {"title": "DevOps Engineer", "company_name": "CloudCo Mumbai", "skills": ["AWS", "Docker", "Kubernetes", "Python"], "location": "Mumbai", "salary_min": 1800000, "salary_max": 3000000, "experience_level": "senior", "description": "DevOps engineer with AWS and Python automation skills."},
        {"title": "Data Scientist", "company_name": "DataCorp Bangalore", "skills": ["Python", "Pandas", "ML", "Statistics"], "location": "Bangalore", "salary_min": 1500000, "salary_max": 2800000, "experience_level": "senior", "description": "Data Scientist proficient in Pandas and Machine Learning."},
        {"title": "Junior Python Developer", "company_name": "SmallTech Pune", "skills": ["Python", "Flask", "MySQL"], "location": "Pune", "salary_min": 400000, "salary_max": 800000, "experience_level": "junior", "description": "Junior developer to assist with backend Python development."},
        {"title": "Senior Backend Engineer", "company_name": "ScaleUp Bangalore", "skills": ["Python", "FastAPI", "Microservices"], "location": "Bangalore", "salary_min": 2200000, "salary_max": 4000000, "experience_level": "senior", "description": "Senior backend engineer to build scalable microservices."},
        {"title": "React Developer", "company_name": "FrontendCo Mumbai", "skills": ["React", "JavaScript", "TypeScript"], "location": "Mumbai", "salary_min": 1000000, "salary_max": 2000000, "experience_level": "mid", "description": "React developer for a modern frontend application."},
        {"title": "Python Intern", "company_name": "InternshipHub Delhi", "skills": ["Python", "Learning"], "location": "Delhi", "salary_min": 240000, "salary_max": 240000, "experience_level": "junior", "description": "Python intern, great learning opportunity."}
    ]

    candidates_data = [
        {"name": "Rohan Sharma", "email": "rohan@example.com", "skills": ["Python", "FastAPI", "PostgreSQL"], "experience_years": 3, "location": "Mumbai", "resume_text": "Built REST APIs using FastAPI and PostgreSQL."},
        {"name": "Priya Patel", "email": "priya@example.com", "skills": ["Python", "Django", "MySQL"], "experience_years": 5, "location": "Bangalore", "resume_text": "Backend development expertise using Django and MySQL."},
        {"name": "Amit Kumar", "email": "amit@example.com", "skills": ["Python", "ML", "TensorFlow"], "experience_years": 4, "location": "Bangalore", "resume_text": "ML projects, data analysis, deep learning with TensorFlow."},
        {"name": "Sneha Reddy", "email": "sneha@example.com", "skills": ["React", "JavaScript", "Python"], "experience_years": 2, "location": "Hyderabad", "resume_text": "Full stack development with React and basic Python skills."},
        {"name": "Vikram Singh", "email": "vikram@example.com", "skills": ["Python", "AWS", "Docker"], "experience_years": 6, "location": "Mumbai", "resume_text": "DevOps, cloud infrastructure, AWS architecture, Docker containers."},
        {"name": "Ananya Iyer", "email": "ananya@example.com", "skills": ["Python", "Data Science", "Pandas"], "experience_years": 3, "location": "Chennai", "resume_text": "Data analysis, ML models, feature engineering using Pandas."},
        {"name": "Rahul Verma", "email": "rahul@example.com", "skills": ["Python", "Flask", "MySQL"], "experience_years": 1, "location": "Pune", "resume_text": "Junior developer, learning fast, building basic APIs in Flask."},
        {"name": "Kavya Nair", "email": "kavya@example.com", "skills": ["Python", "FastAPI", "Microservices"], "experience_years": 4, "location": "Bangalore", "resume_text": "Backend APIs, scalable systems, Microservices architecture."},
        {"name": "Arjun Mehta", "email": "arjun@example.com", "skills": ["JavaScript", "React", "Node.js"], "experience_years": 3, "location": "Mumbai", "resume_text": "Frontend focus, some Python backend knowledge. Good UI/UX skills."},
        {"name": "Divya Krishnan", "email": "divya@example.com", "skills": ["Python", "Django", "REST APIs"], "experience_years": 2, "location": "Delhi", "resume_text": "Web development, designing and building APIs with Django."}
    ]

    for j_data in jobs_data:
        job = Job(**j_data)
        job.embedding = embedding_service.generate_job_embedding(job)
        db.add(job)

    for c_data in candidates_data:
        candidate = Candidate(**c_data)
        candidate.embedding = embedding_service.generate_candidate_embedding(candidate)
        db.add(candidate)

    db.commit()
    print("✓ Created 10 jobs and 10 candidates with embeddings")

if __name__ == "__main__":
    seed_db()
