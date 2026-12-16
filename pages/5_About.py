import streamlit as st
from config import Config

st.set_page_config(page_title="About | HeritageGPT", page_icon="ℹ️")
st.title("About HeritageGPT")
st.write("A retrieval-augmented generation project for Andhra Pradesh heritage and tourism by Raja Mannar.")
st.code("Source files → cleaning/chunking → embeddings → ChromaDB\nQuestion → retrieval → Groq → answer + numbered sources")
st.write("Embedding model:", Config.EMBEDDING_MODEL)
st.write("Language model:", Config.MODEL_NAME)
st.caption("Retrieved source data can contain errors or outdated information. Confirm current travel details independently.")
