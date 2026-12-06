"""Step 10 golden evaluation harness — keyword-matching RAG quality tests."""

import json
from pathlib import Path

import pytest

from qa_agent.agents import qa_expert
from tests.golden.scoring import evaluate_answer

pytestmark = [pytest.mark.golden]

_GOLDEN_PATH = Path(__file__).parent / "golden_set.json"
_entries = json.loads(_GOLDEN_PATH.read_text())


@pytest.mark.parametrize("entry", _entries, ids=[e["id"] for e in _entries])
def test_istqb_question(entry: dict) -> None:
    """Evaluate ISTQB concept questions on correctness, terminology, hallucination."""
    if entry["type"] != "istqb":
        pytest.skip("not an istqb entry")

    answer = qa_expert.answer(entry["question"])

    result = evaluate_answer(answer, entry)
    failures = []
    for name in (
        "concept_correctness",
        "terminology_coverage",
        "hallucination_absence",
    ):
        passed, details = result[name]
        if not passed:
            failures.append(f"{name.replace('_', ' ').capitalize()} FAIL: {details}")

    if failures:
        preview = answer[:300]
        pytest.fail("\n".join(failures) + f"\n\nAnswer (first 300 chars):\n{preview}")


@pytest.mark.parametrize("entry", _entries, ids=[e["id"] for e in _entries])
def test_abstain_trigger(entry: dict) -> None:
    """Verify that out-of-scope questions trigger the abstain response."""
    if entry["type"] != "abstain_trigger":
        pytest.skip("not an abstain_trigger entry")

    answer = qa_expert.answer(entry["question"])
    passed, details = evaluate_answer(answer, entry)["abstain_trigger"]
    assert passed, f"Expected abstain message, got: {details}"
