import json
import logging

from api.core.logging import JsonFormatter, configure_logging


def test_json_formatter_emits_sorted_compact_json() -> None:
    record = logging.LogRecord(
        name="api.test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="hello %s",
        args=("world",),
        exc_info=None,
    )
    record.created = 1_700_000_000.0

    rendered = JsonFormatter().format(record)
    payload = json.loads(rendered)

    assert payload["message"] == "hello world"
    assert payload["level"] == "INFO"
    assert payload["logger"] == "api.test"
    assert "time" in payload
    assert "\n" not in rendered


def test_configure_logging_replaces_handlers_and_sets_level() -> None:
    root = logging.getLogger()
    original_handlers = list(root.handlers)
    original_level = root.level
    try:
        configure_logging("debug")
        assert root.level == logging.DEBUG
        assert len(root.handlers) == 1
        assert isinstance(root.handlers[0].formatter, JsonFormatter)
    finally:
        root.handlers = original_handlers
        root.setLevel(original_level)
