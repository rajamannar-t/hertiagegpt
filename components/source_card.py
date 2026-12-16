import streamlit as st


def show_source_card(source):
    with st.container(border=True):
        st.text(f"[SOURCE {source.get('source_number', '?')}] {source.get('title', 'Unknown')}")
        st.caption(f"{source.get('district', '')} | {source.get('source_file', '')}")
        distance = source.get("distance")
        if distance is not None:
            st.caption(f"Cosine distance: {distance:.3f} (lower is closer)")
        if source.get("excerpt"):
            st.text(source["excerpt"])
