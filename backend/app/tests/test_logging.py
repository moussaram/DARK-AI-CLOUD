import logging

from app.core.logging import RedactingFilter


def _filtered(msg: str) -> str:
    record = logging.LogRecord("t", logging.INFO, __file__, 1, msg, (), None)
    RedactingFilter().filter(record)
    return record.getMessage()


def test_api_key_and_bearer_are_masked():
    assert "abc123" not in _filtered("clé dak_live_abc123")
    assert "tok.en-1" not in _filtered("Authorization: Bearer tok.en-1")
    assert "hunter2" not in _filtered("password=hunter2")
