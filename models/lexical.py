"""Dependency-free BM25 for the small, local HeritageGPT corpus."""
from collections import Counter
import math
import unicodedata


def tokenize(text):
    """Unicode-aware, case-insensitive words (including place names)."""
    # Preserve combining marks (important for Telugu and accented names).
    words, current = [], []
    for char in unicodedata.normalize("NFC", str(text).casefold()):
        kind = unicodedata.category(char)[0]
        if kind in {"L", "N"} or (kind == "M" and current):
            current.append(char)
        elif current:
            words.append("".join(current))
            current = []
    if current:
        words.append("".join(current))
    return words


class BM25Index:
    def __init__(self, documents, k1=1.5, b=0.75):
        if k1 <= 0 or not 0 <= b <= 1:
            raise ValueError("Invalid BM25 parameters.")
        self.k1, self.b = k1, b
        self.terms = {}
        self.df = Counter()
        for item in documents:
            meta = item["metadata"]
            # Titles and district names give lexical search a place-name signal.
            text = " ".join([str(meta.get("title", "")), str(meta.get("title", "")),
                             str(meta.get("district", "")), str(meta.get("category", "")),
                             item["text"]])
            terms = Counter(tokenize(text))
            self.terms[item["id"]] = terms
            self.df.update(terms.keys())
        self.lengths = {key: sum(terms.values()) for key, terms in self.terms.items()}
        self.avg_length = sum(self.lengths.values()) / max(1, len(self.lengths))

    def search(self, query, limit):
        if limit < 1:
            raise ValueError("limit must be positive.")
        if not self.avg_length:
            return []
        tokens = set(tokenize(query))
        n = len(self.terms)
        ranked = []
        for key, terms in self.terms.items():
            norm = self.k1 * (1 - self.b + self.b * self.lengths[key] / self.avg_length)
            score = 0.0
            for token in tokens:
                tf = terms[token]
                if tf:
                    df = self.df[token]
                    idf = math.log1p((n - df + 0.5) / (df + 0.5))
                    score += idf * tf * (self.k1 + 1) / (tf + norm)
            if score > 0:
                ranked.append((key, score))
        return sorted(ranked, key=lambda row: (-row[1], row[0]))[:limit]


def reciprocal_rank_fusion(rankings, constant=60):
    """Fuse rank positions instead of incompatible cosine/BM25 scores."""
    if constant < 1:
        raise ValueError("RRF constant must be positive.")
    scores = {}
    for ranking in rankings:
        seen = set()
        for rank, key in enumerate(ranking, 1):
            if key not in seen:
                scores[key] = scores.get(key, 0.0) + 1 / (constant + rank)
                seen.add(key)
    return sorted(scores.items(), key=lambda row: (-row[1], row[0]))
