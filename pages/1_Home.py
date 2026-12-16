import streamlit as st
from components.metrics import show_metrics

st.set_page_config(page_title="Home | HeritageGPT", page_icon="🏛️")
st.title("HeritageGPT")
st.write("Explore Andhra Pradesh heritage using a source-grounded AI assistant.")
st.page_link("app.py", label="Open chat", icon="💬")
st.page_link("pages/3_Explorer.py", label="Browse tourism records", icon="🗺️")
show_metrics()
