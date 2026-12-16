import streamlit as st
from components.metrics import load_places
from preprocessing.ingest_knowledge_base import clean
from urllib.parse import urljoin

st.set_page_config(page_title="Explorer | HeritageGPT", page_icon="🗺️")
st.title("Explore Andhra Pradesh")

try:
    places = load_places()
except (OSError, ValueError):
    st.error("Tourism data could not be loaded.")
    st.stop()

districts = sorted({clean(p.get("district")) for p in places if p.get("district")})
district = st.selectbox("District (as recorded in dataset)", ["All districts", *districts])
search = st.text_input("Search destination name").strip().casefold()
filtered = [
    p for p in places
    if (district == "All districts" or clean(p.get("district")) == district)
    and search in clean(p.get("name")).casefold()
]
st.caption(f"{len(filtered)} matching records")
if not filtered:
    st.info("No destinations match your search.")
for place in filtered:
    with st.expander(clean(place.get("name")) or "Unnamed destination"):
        st.caption(clean(place.get("district")) or "District unavailable")
        for label, key in [("Overview", "overview"), ("History", "history"),
                           ("Significance", "significance"), ("How to reach", "how_to_reach")]:
            value = clean(place.get(key))
            if value:
                st.markdown(f"**{label}**")
                st.text(value)
        url = urljoin(clean(place.get("source_url")), clean(place.get("url")))
        if url.startswith(("https://", "http://")):
            st.link_button("View source", url)
