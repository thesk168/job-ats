import os
import logging
from sentence_transformers import SentenceTransformer
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

class EmbeddingService:
    _instance = None
    _model = None

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(EmbeddingService, cls).__new__(cls)
            model_name = os.getenv("SENTENCE_TRANSFORMER_MODEL", "all-MiniLM-L6-v2")
            try:
                cls._model = SentenceTransformer(model_name)
                logger.info(f"Loaded SentenceTransformer model: {model_name}")
            except Exception as e:
                logger.error(f"Failed to load SentenceTransformer model: {e}")
                cls._model = None
        return cls._instance

    @property
    def model(self):
        return self._model

    def generate_embedding(self, text: str) -> list[float]:
        if not self.model:
            raise ValueError("Model not loaded")
        try:
            return self.model.encode(text).tolist()
        except Exception as e:
            logger.error(f"Failed to generate embedding: {e}")
            raise

    def generate_job_embedding(self, job) -> list[float]:
        text = f"{job.title} {job.description} {' '.join(job.skills)} {job.company_name}"
        return self.generate_embedding(text)

    def generate_candidate_embedding(self, candidate) -> list[float]:
        text = f"{candidate.name} {' '.join(candidate.skills)} {candidate.resume_text} {candidate.experience_years} years experience {candidate.location}"
        return self.generate_embedding(text)
