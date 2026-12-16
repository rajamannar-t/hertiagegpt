import streamlit as st
from config import Config


def show_sidebar():
    with st.sidebar:
        st.title(Config.APP_NAME)
        st.caption(Config.MODEL_NAME)
        st.caption(Config.EMBEDDING_MODEL)
