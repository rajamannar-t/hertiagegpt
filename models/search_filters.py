"""Explicit metadata filtering against existing canonical chunk metadata."""
from dataclasses import dataclass


def category_values(value):
    return [part.strip() for part in str(value or "").split(",") if part.strip()]


@dataclass(frozen=True)
class SearchFilters:
    district: str = ""
    category: str = ""

    @property
    def active(self):
        return bool(self.district.strip() or self.category.strip())

    def matches(self, metadata):
        district = self.district.strip().casefold()
        category = self.category.strip().casefold()
        return (
            (not district or district == str(metadata.get("district") or "").strip().casefold())
            and (not category or category in {
                value.casefold() for value in category_values(metadata.get("category"))
            })
        )


def filter_options(corpus):
    """Return actual dataset values, not invented categories or districts."""
    districts = sorted({str(row["metadata"].get("district") or "").strip()
                        for row in corpus} - {""})
    categories = sorted({value for row in corpus for value in
                         category_values(row["metadata"].get("category"))})
    return districts, categories


def filtered_corpus(db, filters):
    corpus = db.fetch_corpus()
    return [row for row in corpus if not filters or filters.matches(row["metadata"])]


def where_for(corpus, filters):
    """Translate matched exact field values to a supported Chroma predicate.

    Each field is independent; filtering the full original corpus before this
    step preserves AND semantics, including multiple comma-separated categories.
    """
    if not filters or not filters.active:
        return None
    if not corpus:
        raise ValueError("where_for requires a non-empty eligible corpus.")
    clauses = []
    if filters.district.strip():
        values = sorted({row["metadata"]["district"] for row in corpus})
        clauses.append({"district": {"$in": values}})
    if filters.category.strip():
        values = sorted({row["metadata"]["category"] for row in corpus})
        clauses.append({"category": {"$in": values}})
    return clauses[0] if len(clauses) == 1 else {"$and": clauses}
