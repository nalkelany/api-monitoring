import runpy
from pathlib import Path

import pytest
from notification_engine.telegram_alert import (
    TelegramAlertError,
    send_telegram_alert,
)


def test_send_telegram_alert_missing_credentials(monkeypatch):
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    monkeypatch.delenv("TELEGRAM_CHAT_ID", raising=False)

    with pytest.raises(ValueError, match="Telegram credentials are missing."):
        send_telegram_alert("Test message")


def test_send_telegram_alert_success(monkeypatch):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "test-token")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "123456")

    captured = {}

    class MockResponse:
        status_code = 200

        def json(self):
            return {"ok": True, "result": {"message_id": 123}}

    def mock_post(url, json, timeout):
        captured["url"] = url
        captured["payload"] = json
        captured["timeout"] = timeout
        return MockResponse()

    monkeypatch.setattr(
        "notification_engine.telegram_alert.requests.post",
        mock_post,
    )

    result = send_telegram_alert("Test message")

    assert captured["url"] == ("https://api.telegram.org/bottest-token/sendMessage")
    assert captured["payload"] == {
        "chat_id": "123456",
        "text": "Test message",
    }
    assert captured["timeout"] == 10
    assert result["ok"] is True


def test_send_telegram_alert_http_error(monkeypatch):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "test-token")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "123456")

    class MockResponse:
        status_code = 403

    monkeypatch.setattr(
        "notification_engine.telegram_alert.requests.post",
        lambda *args, **kwargs: MockResponse(),
    )

    with pytest.raises(
        TelegramAlertError,
        match="Telegram HTTP error: 403",
    ) as exc_info:
        send_telegram_alert("Test message")

    assert "test-token" not in str(exc_info.value)


def test_send_telegram_alert_connection_error(monkeypatch):
    import requests

    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "test-token")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "123456")

    def mock_post(*args, **kwargs):
        raise requests.exceptions.ConnectionError("Connection failed")

    monkeypatch.setattr(
        "notification_engine.telegram_alert.requests.post",
        mock_post,
    )

    with pytest.raises(
        TelegramAlertError,
        match="Telegram connection failed.",
    ):
        send_telegram_alert("Test message")


def test_send_telegram_alert_timeout(monkeypatch):
    import requests

    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "test-token")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "123456")

    def mock_post(*args, **kwargs):
        raise requests.exceptions.Timeout("Request timed out")

    monkeypatch.setattr(
        "notification_engine.telegram_alert.requests.post",
        mock_post,
    )

    with pytest.raises(
        TelegramAlertError,
        match="Telegram request timed out.",
    ):
        send_telegram_alert("Test message")


def test_send_telegram_alert_api_error(monkeypatch):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "test-token")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "123456")

    class MockResponse:
        status_code = 200

        def json(self):
            return {
                "ok": False,
                "description": "Bad Request: chat not found",
            }

    monkeypatch.setattr(
        "notification_engine.telegram_alert.requests.post",
        lambda *args, **kwargs: MockResponse(),
    )

    with pytest.raises(
        TelegramAlertError,
        match="Telegram API error: Bad Request: chat not found",
    ):
        send_telegram_alert("Test message")


def test_send_telegram_alert_invalid_json(monkeypatch):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "test-token")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "123456")

    class MockResponse:
        status_code = 200

        def json(self):
            raise ValueError("Invalid JSON")

    monkeypatch.setattr(
        "notification_engine.telegram_alert.requests.post",
        lambda *args, **kwargs: MockResponse(),
    )

    with pytest.raises(
        TelegramAlertError,
        match="Telegram returned an invalid JSON response.",
    ):
        send_telegram_alert("Test message")


def test_telegram_alert_main_execution(monkeypatch, capsys):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "test-token")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "123456")

    class MockResponse:
        status_code = 200

        def json(self):
            return {"ok": True}

    def mock_post(url, json, timeout):
        assert "test-token" in url
        assert json["chat_id"] == "123456"
        assert json["text"] == ("API Monitoring: Telegram Alert is working!")
        assert timeout == 10
        return MockResponse()

    monkeypatch.setattr("requests.post", mock_post)

    module_path = (
        Path(__file__).resolve().parents[2]
        / "project"
        / "notification_engine"
        / "telegram_alert.py"
    )

    runpy.run_path(str(module_path), run_name="__main__")

    captured = capsys.readouterr()
    assert "Telegram alert sent successfully." in captured.out


def test_send_telegram_alert_invalid_response_format(monkeypatch):
    from notification_engine.telegram_alert import TelegramAlertError

    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "test-token")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "123456")

    class MockResponse:
        status_code = 200

        def json(self):
            return []

    monkeypatch.setattr(
        "notification_engine.telegram_alert.requests.post",
        lambda *args, **kwargs: MockResponse(),
    )

    with pytest.raises(
        TelegramAlertError,
        match="invalid response format",
    ):
        send_telegram_alert("Test message")


def test_send_telegram_alert_request_exception(monkeypatch):
    import requests

    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "test-token")
    monkeypatch.setenv("TELEGRAM_CHAT_ID", "123456")

    def mock_post(*args, **kwargs):
        raise requests.exceptions.RequestException("Unexpected request failure")

    monkeypatch.setattr(
        "notification_engine.telegram_alert.requests.post",
        mock_post,
    )

    with pytest.raises(
        TelegramAlertError,
        match="Telegram HTTP request failed.",
    ):
        send_telegram_alert("Test message")
