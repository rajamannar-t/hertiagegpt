"""Conservative deterministic expansion; no additional LLM call or hidden filter."""
import re

# Expand known alternative names only. Preserve the original phrase for BM25.
_ALIASES = (
    (r"\b(?:vizag|vizagapatam)\b", "Visakhapatnam"),
    (r"\b(?:bheemunipatnam|bhimili)\b", "Bheemili Beach"),
    (r"\b(?:borra guhalu|borra guhālu)\b", "Borra Caves"),
    (r"\b(?:tirupati balaji|tirumala balaji)\b", "Sri Venkateshwara Swamy Temple"),
    (r"\b(?:ethipothala|ettipotala)\b", "Ettipotala Waterfalls"),
)


def rewrite_query(query):
    query = " ".join(str(query or "").split())
    if not query:
        return ""
    expansions = []
    if re.search(r"\bAP\b|\bA\.P\.(?=\s|$)", query, re.IGNORECASE):
        if "andhra pradesh" not in query.casefold():
            expansions.append("Andhra Pradesh")
    for pattern, canonical in _ALIASES:
        if re.search(pattern, query, re.IGNORECASE) and canonical.casefold() not in query.casefold():
            expansions.append(canonical)
    return " ".join([query, *expansions])
