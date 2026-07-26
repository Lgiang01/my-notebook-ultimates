from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Iterable

_CITATION_PATTERN = re.compile(
    r"\[((?:source|note|insight):[a-zA-Z0-9_\-:]+)\]"
)


@dataclass(frozen=True)
class CitationValidation:
    valid: tuple[str, ...]
    invalid: tuple[str, ...]
    status: str
    warnings: tuple[str, ...]


def extract_citations(text: str) -> tuple[str, ...]:
    """Extract unique citation IDs while preserving first-seen order."""
    return tuple(dict.fromkeys(_CITATION_PATTERN.findall(text or "")))


def validate_citations(
    text: str,
    allowed_ids: Iterable[str],
    *,
    require_citations: bool,
    insufficient_evidence: bool = False,
) -> CitationValidation:
    """Validate model-produced citation IDs against supplied context IDs."""
    allowed = frozenset(str(item_id) for item_id in allowed_ids)
    extracted = extract_citations(text)
    valid = tuple(item_id for item_id in extracted if item_id in allowed)
    invalid = tuple(item_id for item_id in extracted if item_id not in allowed)
    warnings: list[str] = []

    if invalid:
        warnings.append("Output contains citations outside the allowed context.")
    if require_citations and allowed and not valid and not insufficient_evidence:
        warnings.append("Required citations are missing from the grounded answer.")

    if require_citations and allowed and not valid and not insufficient_evidence:
        status = "FAIL"
    elif invalid:
        status = "WARNING"
    else:
        status = "PASS"

    return CitationValidation(
        valid=valid,
        invalid=invalid,
        status=status,
        warnings=tuple(warnings),
    )
