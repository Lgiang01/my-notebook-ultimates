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
    """Xác minh tính đúng đắn và toàn vẹn của thẻ trích dẫn nguồn (Citation Validation).
    
    Cơ chế thực thi (Mechanisms):
    - [L33-L34]: Đọc danh sách ID được phép và dùng extract_citations() bóc tách toàn bộ mã trích dẫn dạng `[source:...]` hoặc `[note:...]`.
    - [L35-L36]: Phân loại trích dẫn hợp lệ (valid) và trích dẫn giả mạo/ngoài ngữ cảnh (invalid).
    - [L39-L50]: Đánh giá trạng thái kết quả (PASS / WARNING / FAIL). Nếu thiếu trích dẫn khi require_citations=True sẽ ném lỗi trạng thái FAIL.
    """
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
