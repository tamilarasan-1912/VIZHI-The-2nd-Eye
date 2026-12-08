from __future__ import annotations

import json
import logging

from app.core.logging import JsonFormatter


def _record(msg: str, **extra: object) -> logging.LogRecord:
    record = logging.LogRecord("vizhi.test", logging.INFO, __file__, 1, msg, (), None)
    for key, value in extra.items():
        setattr(record, key, value)
    return record


def test_emits_single_line_json_with_extras() -> None:
    line = JsonFormatter().format(_record("hello", request_id="abc", status=200))
    assert "\n" not in line
    payload = json.loads(line)
    assert payload["msg"] == "hello"
    assert payload["level"] == "INFO"
    assert payload["logger"] == "vizhi.test"
    assert payload["request_id"] == "abc"
    assert payload["status"] == 200
    assert payload["ts"].endswith("+00:00")


def test_keeps_tamil_text_readable() -> None:
    payload = JsonFormatter().format(_record("எச்சரிக்கை"))
    assert "எச்சரிக்கை" in payload
