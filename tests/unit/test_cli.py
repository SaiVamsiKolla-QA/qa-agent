import argparse
from unittest.mock import patch

import pytest

from qa_agent.cli import _cmd_ask, _cmd_ingest, _cmd_ping
from qa_agent.llm_client import MimikUnavailableError


def test_cmd_ping_prints_reply_on_success(capsys: pytest.CaptureFixture) -> None:
    args = argparse.Namespace()
    with patch("qa_agent.cli.chat", return_value="pong"):
        _cmd_ping(args)
    assert "mimik reachable. model reply: pong" in capsys.readouterr().out


def test_cmd_ping_exits_with_error_on_mimik_unavailable(
    capsys: pytest.CaptureFixture,
) -> None:
    args = argparse.Namespace()
    with patch("qa_agent.cli.chat", side_effect=MimikUnavailableError("test failure")):
        with pytest.raises(SystemExit) as exc_info:
            _cmd_ping(args)
    assert exc_info.value.code == 1
    stderr = capsys.readouterr().err
    assert "Error: mimik is not reachable" in stderr
    assert "test failure" in stderr


def test_cmd_ask_calls_qa_expert_and_prints_result(
    capsys: pytest.CaptureFixture,
) -> None:
    args = argparse.Namespace(question="What is metamorphic testing?")
    with patch(
        "qa_agent.cli.qa_expert.answer", return_value="test answer"
    ) as mock_answer:
        _cmd_ask(args)
    assert "test answer" in capsys.readouterr().out
    mock_answer.assert_called_once_with(args.question)


def test_cmd_ask_exits_with_error_on_mimik_unavailable(
    capsys: pytest.CaptureFixture,
) -> None:
    """_cmd_ask handles MimikUnavailableError consistently with _cmd_ping."""
    args = argparse.Namespace(question="What is metamorphic testing?")
    with patch(
        "qa_agent.cli.qa_expert.answer",
        side_effect=MimikUnavailableError("test ask failure"),
    ):
        with pytest.raises(SystemExit) as exc_info:
            _cmd_ask(args)
    assert exc_info.value.code == 1
    stderr = capsys.readouterr().err
    assert "Error: mimik is not reachable" in stderr
    assert "test ask failure" in stderr


def test_cmd_ingest_delegates_safe_replacement(tmp_path) -> None:
    """The CLI delegates replacement ownership without resetting storage itself."""
    chunks = [{"text": "synthetic chunk"}]
    with (
        patch("qa_agent.cli.pdf_loader.load_pdf", return_value=[{"page": 1}]),
        patch("qa_agent.cli.chunker.chunk_texts", return_value=chunks),
        patch("qa_agent.cli.vector_store.add_chunks") as add,
        patch("qa_agent.cli.vector_store.reset_collection") as reset,
    ):
        _cmd_ingest(argparse.Namespace(pdf_path=tmp_path / "synthetic.pdf"))
    add.assert_called_once_with(chunks, replace=True)
    reset.assert_not_called()
