"""Shared source-number syntax checks (not factual entailment)."""
import re

# Support bracketed and plain source references, Unicode whitespace, and
# common Markdown labels like "**Source:** 1" or "Source #1".
_SOURCE_REFERENCES = re.compile(
    r"\bsources?(?:\s|\*|_|:|#)+"
    r"(\d+(?:\s*(?:[,;&/–—-]|\band\b)\s*(?:sources?\s+)?\d+)*)\b",
    re.IGNORECASE,
)


def reference_numbers(answer):
    """Extract explicit source-number references, excluding ordinary dates."""
    return {
        int(number)
        for match in _SOURCE_REFERENCES.finditer(answer or "")
        for number in re.findall(r"\d+", match.group(1))
    }


def citation_error(answer, valid_numbers):
    """Return an error when references are absent or outside the available set."""
    references = reference_numbers(answer)
    if not references:
        return "No numbered source references found in the answer."
    invalid = references - set(valid_numbers)
    if invalid:
        return f"Invalid source numbers: {sorted(invalid)}; available: {sorted(valid_numbers)}."
    return None
