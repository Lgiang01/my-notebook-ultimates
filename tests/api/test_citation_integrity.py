from my_notebook.utils.citations import validate_citations


def test_validate_citations_filters_unknown_ids_and_preserves_order() -> None:
    result = validate_citations(
        "Claim [source:1], repeat [source:1], fake [source:999], note [note:2].",
        allowed_ids=["source:1", "note:2"],
        require_citations=True,
    )

    assert result.valid == ("source:1", "note:2")
    assert result.invalid == ("source:999",)
    assert result.status == "WARNING"


def test_validate_citations_marks_uncited_grounded_answer() -> None:
    result = validate_citations(
        "A factual answer without evidence tags.",
        allowed_ids=["source:1"],
        require_citations=True,
    )

    assert result.valid == ()
    assert result.status == "FAIL"
    assert "missing" in result.warnings[0].lower()


def test_validate_citations_allows_explicit_no_evidence_answer() -> None:
    result = validate_citations(
        "Không đủ bằng chứng trong ngữ cảnh để trả lời.",
        allowed_ids=["source:1"],
        require_citations=True,
        insufficient_evidence=True,
    )

    assert result.status == "PASS"
