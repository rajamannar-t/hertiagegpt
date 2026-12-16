import streamlit as st
from components.chat import show_chat

st.set_page_config(page_title="Chat | HeritageGPT", page_icon="💬")
show_chat()
