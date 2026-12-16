import streamlit as st
from collections import Counter
from components.metrics import load_places, show_metrics
from config import Config

st.set_page_config(page_title="Statistics | HeritageGPT", page_icon="📊")
st.title("Knowledge base statistics")
show_metrics()
try:
    places = load_places()
except (OSError, ValueError):
    st.warning("Dataset breakdown unavailable.")
else:
    st.subheader("Recorded tourism types")
    st.table([{"Tourism type": k, "Records": v} for k, v in
              Counter(p.get("tourism_type") or "Unknown" for p in places).most_common()])
    st.subheader("Recorded districts")
    st.table([{"District": k, "Records": v} for k, v in
              Counter(p.get("district") or "Unknown" for p in places).most_common()])
st.write("Embedding model:", Config.EMBEDDING_MODEL)
st.write("Vector collection:", Config.COLLECTION_NAME)
st.caption("Latency and answer accuracy have not been measured here. Run the retrieval evaluation separately.")
