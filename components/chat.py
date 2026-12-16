"""Legacy page entry point; the canonical chat lives in app.py."""
import streamlit as st


def show_chat():
    st.page_link("app.py", label="Open HeritageGPT chat", icon="💬")
