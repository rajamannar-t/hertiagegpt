"""Measure actual dataset and vector collection counts."""
import json
import logging
import streamlit as st
from config import Config
from models.database import VectorDatabase

logger = logging.getLogger(__name__)


def load_places():
    records = json.loads(Config.KNOWLEDGE_FILE.read_text(encoding="utf-8-sig"))
    if not isinstance(records, list) or not all(isinstance(r, dict) for r in records):
        raise ValueError("Expected a list of tourism records.")
    return records


def show_metrics():
    cols = st.columns(3)
    try:
        places = len(load_places())
    except (OSError, ValueError):
        places = "Unavailable"
    try:
        chunks = VectorDatabase().count()
    except Exception as exc:
        logger.warning("Vector count unavailable: %s", type(exc).__name__)
        chunks = "Unavailable"
    cols[0].metric("Tourism records", places)
    cols[1].metric("Indexed chunks", chunks)
    cols[2].metric("LLM", Config.MODEL_NAME)
