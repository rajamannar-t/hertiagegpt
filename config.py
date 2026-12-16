
"""
config.py

Configuration settings for HeritageGPT.

Author: Sai Raja
Project: HeritageGPT
"""

import os
from pathlib import Path
from dotenv import load_dotenv


# ---------------------------------------------------
# Project Root Directory
# ---------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent


# ---------------------------------------------------
# Load Environment Variables
# ---------------------------------------------------

load_dotenv(BASE_DIR / ".env")


class Config:
    """
    Central configuration class.
    """

    # =================================================
    # API Keys
    # =================================================

    GROQ_API_KEY = os.getenv("GROQ_API_KEY")

    # =================================================
    # LLM Configuration
    # =================================================

    MODEL_NAME = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")

    TEMPERATURE = 0.2

    # Completion budget includes reasoning tokens for reasoning models.
    # Keep these configurable without editing tracked project files.
    MAX_TOKENS = int(os.getenv("GROQ_MAX_COMPLETION_TOKENS", "3072"))
    RETRY_MAX_TOKENS = int(os.getenv("GROQ_RETRY_COMPLETION_TOKENS", "6144"))
    QUERY_MAX_TOKENS = int(os.getenv("GROQ_QUERY_COMPLETION_TOKENS", "2048"))

    # =================================================
    # Embedding Model
    # =================================================

    EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"

    # =================================================
    # ChromaDB
    # =================================================

    CHROMA_DB_PATH = str(BASE_DIR / "vector_db" / "chroma_db")

    # Combined tourism dataset collection
    COLLECTION_NAME = "heritage_v2_cosine"

    DISTANCE_METRIC = "cosine"

    # =================================================
    # Retrieval
    # =================================================

    TOP_K = 5
    # Keep the Phase 1 baseline selectable for fair comparisons.
    RETRIEVAL_MODE = os.getenv("RAG_RETRIEVAL_MODE", "dense").lower()
    CANDIDATE_K = 20
    RRF_CONSTANT = 60
    RERANK_MODEL = "cross-encoder/ms-marco-MiniLM-L-6-v2"
    # An optional query-level cosine-distance gate; calibrate before enabling.
    MAX_DISTANCE = os.getenv("RAG_MAX_DISTANCE", "").strip()

    # =================================================
    # Dataset
    # =================================================

    DATASET_FOLDER = str(BASE_DIR / "datasets")

    KNOWLEDGE_FILE = (
        BASE_DIR / "datasets" / "aptourism_places.json"
    )


    # =================================================
    # Logging
    # =================================================

    LOG_LEVEL = "INFO"

    LOG_FILE = str(BASE_DIR / "logs" / "heritage.log")

    # =================================================
    # Validation
    # =================================================

    SUPPORTED_CATEGORIES = [
        "Temple",
        "Fort",
        "Museum",
        "Festival",
        "Beach",
        "Waterfall",
        "Cave",
        "Wildlife",
        "Lake",
        "Hill Station",
        "Nature and Beauty",
        "Nature and Wildlife",
        "Religious",
        "Historic & Heritage"
    ]

    # =================================================
    # Application
    # =================================================

    APP_NAME = "HeritageGPT"

    VERSION = "1.4.0"
