"""Deterministic golden policy checks, without calling mimik."""

import pytest

from qa_agent.agents.qa_expert import ABSTAIN_MESSAGE
from tests.golden.scoring import evaluate_answer

CASE = {
    "type": "istqb",
    "expected_keywords": ["alpha", "beta", "gamma", "delta"],
    "canonical_terms": ["ISTQB"],
    "banned_phrases": ["incorrect topic"],
    "expected_topics": ["testing"],
}


@pytest.mark.parametrize(
    "answer, failed_dimension",
    [
        ("ALPHA beta gamma ISTQB testing", None),
        ("alpha beta ISTQB testing", "concept_correctness"),
        ("alpha beta gamma testing", "terminology_coverage"),
        ("alpha beta gamma ISTQB", "hallucination_absence"),
        ("alpha beta gamma ISTQB testing incorrect topic", "hallucination_absence"),
    ],
)
def test_evaluation_preserves_each_independent_dimension(
    answer: str, failed_dimension: str | None
) -> None:
    result = evaluate_answer(answer, CASE)
    assert result["answer"] == answer
    assert result["overall"] is (failed_dimension is None)
    for name in (
        "concept_correctness",
        "terminology_coverage",
        "hallucination_absence",
    ):
        assert result[name][0] is (name != failed_dimension)
    assert result["concept_correctness"][1]["missing"]


@pytest.mark.parametrize(
    "answer, passes", [(ABSTAIN_MESSAGE, True), ("invented", False)]
)
def test_evaluation_preserves_exact_abstention(answer: str, passes: bool) -> None:
    result = evaluate_answer(answer, {"type": "abstain_trigger"})
    assert result["overall"] is passes
    assert result["abstain_trigger"][1]["matches_abstain"] is passes


def test_unknown_case_type_fails_explicitly() -> None:
    with pytest.raises(ValueError, match="Unsupported"):
        evaluate_answer("answer", {"type": "unknown"})
