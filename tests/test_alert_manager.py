import notification_engine.alert_manager as alert_manager
from notification_engine.alert_manager import create_and_send_batch_alert
from notification_engine.alert_manager import send_alert, format_alert


def test_batch_alert_sends_one_message_to_each_channel(monkeypatch):

    alerts = [
        {
            "alert_type": "API DOWN",
            "url": "https://api1.example.com",
            "status": "Timeout",
            "response_time_ms": 2000,
        },
        {
            "alert_type": "SLOW RESPONSE",
            "url": "https://api2.example.com",
            "status": "Healthy",
            "response_time_ms": 1500,
        },
    ]

    telegram_messages = []
    email_messages = []

    monkeypatch.setattr(
        alert_manager,
        "send_telegram_alert",
        lambda message: telegram_messages.append(message),
    )

    monkeypatch.setattr(
        alert_manager,
        "send_email_alert",
        lambda subject, message: email_messages.append(
            {"subject": subject, "message": message}
        ),
    )

    results = alert_manager.create_and_send_batch_alert(alerts)

    # Verify one call per channel
    assert len(telegram_messages) == 1
    assert len(email_messages) == 1

    # Verify both channels received the same message
    assert telegram_messages[0] == email_messages[0]["message"]

    # Verify all alerts are included
    message = telegram_messages[0]

    assert "API DOWN" in message
    assert "SLOW RESPONSE" in message
    assert "api1.example.com" in message
    assert "api2.example.com" in message
    assert "Total Alerts: 2" in message

    # Verify delivery results
    assert results == {"telegram": "success", "email": "success"}


def test_empty_batch_does_not_send_alerts(monkeypatch):
    calls = {"telegram": 0, "email": 0}

    def mock_telegram(message):
        calls["telegram"] += 1

    def mock_email(subject, message):
        calls["email"] += 1

    monkeypatch.setattr(
        "notification_engine.alert_manager.send_telegram_alert",
        mock_telegram,
    )
    monkeypatch.setattr(
        "notification_engine.alert_manager.send_email_alert",
        mock_email,
    )

    result = create_and_send_batch_alert([])

    assert result == {}
    assert calls["telegram"] == 0
    assert calls["email"] == 0


def test_both_channels_fail(monkeypatch):
    def mock_telegram(message):
        raise Exception("Telegram error")

    def mock_email(subject, message):
        raise Exception("Email error")

    monkeypatch.setattr(
        "notification_engine.alert_manager.send_telegram_alert",
        mock_telegram,
    )
    monkeypatch.setattr(
        "notification_engine.alert_manager.send_email_alert",
        mock_email,
    )

    result = send_alert("Test Subject", "Test Message")

    assert result["telegram"] == "failed: Exception"
    assert result["email"] == "failed: Exception"


def test_telegram_succeeds_when_email_fails(monkeypatch):
    def mock_telegram(message):
        return None

    def mock_email(subject, message):
        raise Exception("Email error")

    monkeypatch.setattr(
        "notification_engine.alert_manager.send_telegram_alert",
        mock_telegram,
    )
    monkeypatch.setattr(
        "notification_engine.alert_manager.send_email_alert",
        mock_email,
    )

    result = send_alert("Test Subject", "Test Message")

    assert result["telegram"] == "success"
    assert result["email"] == "failed: Exception"


def test_format_alert_contains_expected_fields():
    message = format_alert(
        "API Down",
        "https://example.com",
        "Connection Failed",
        1500,
    )

    assert "[API Down]" in message
    assert "URL: https://example.com" in message
    assert "Status: Connection Failed" in message
    assert "Response Time: 1500 ms" in message
    assert "Time:" in message


def test_batch_alert_contains_all_alerts(monkeypatch):
    captured = {}

    def mock_send_alert(subject, message):
        captured["subject"] = subject
        captured["message"] = message
        return {"telegram": "success", "email": "success"}

    monkeypatch.setattr(
        "notification_engine.alert_manager.send_alert",
        mock_send_alert,
    )

    alerts = [
        {
            "alert_type": "API Down",
            "url": "https://example.com",
            "status": "Connection Failed",
            "response_time_ms": 1500,
        },
        {
            "alert_type": "Slow Response",
            "url": "https://test.com",
            "status": "Healthy",
            "response_time_ms": 2500,
        },
    ]

    result = create_and_send_batch_alert(alerts)

    assert captured["subject"] == "API Monitoring: 2 Alerts"
    assert "1. API Down" in captured["message"]
    assert "2. Slow Response" in captured["message"]
    assert "https://example.com" in captured["message"]
    assert "https://test.com" in captured["message"]
    assert "Total Alerts: 2" in captured["message"]
    assert result["telegram"] == "success"


def test_batch_alert_with_multiple_alerts(monkeypatch):
    captured = {}

    def mock_send_alert(subject, message):
        captured["subject"] = subject
        captured["message"] = message
        return {"telegram": "success", "email": "success"}

    monkeypatch.setattr("notification_engine.alert_manager.send_alert", mock_send_alert)

    alerts = [
        {
            "alert_type": "Timeout",
            "url": "https://api-one.com",
            "status": "Timeout",
            "response_time_ms": 10000,
        },
        {
            "alert_type": "HTTP Error",
            "url": "https://api-two.com",
            "status": 500,
            "response_time_ms": 250,
        },
    ]

    result = create_and_send_batch_alert(alerts)

    assert result == {"telegram": "success", "email": "success"}
    assert captured["subject"] == "API Monitoring: 2 Alerts"
    assert "1. Timeout" in captured["message"]
    assert "2. HTTP Error" in captured["message"]
    assert "Total Alerts: 2" in captured["message"]


def test_create_and_send_alert(monkeypatch):
    captured = {}

    def mock_send_alert(subject, message):
        captured["subject"] = subject
        captured["message"] = message
        return {"telegram": "success", "email": "success"}

    monkeypatch.setattr(alert_manager, "send_alert", mock_send_alert)

    result = alert_manager.create_and_send_alert(
        "API Down",
        "https://example.com",
        "Connection Failed",
        1500,
    )

    assert captured["subject"] == "API Monitoring Alert: API Down"
    assert "[API Down]" in captured["message"]
    assert "https://example.com" in captured["message"]
    assert "Connection Failed" in captured["message"]
    assert "1500 ms" in captured["message"]
    assert result == {"telegram": "success", "email": "success"}


def test_send_alert_does_not_log_sensitive_exception(caplog):
    secret = "test-secret-token"

    def mock_telegram(message):
        raise Exception(f"Request failed: {secret}")

    def mock_email(subject, message):
        raise Exception(f"Email failed: {secret}")

    import pytest

    with pytest.MonkeyPatch.context() as monkeypatch:
        monkeypatch.setattr(
            alert_manager,
            "send_telegram_alert",
            mock_telegram,
        )
        monkeypatch.setattr(
            alert_manager,
            "send_email_alert",
            mock_email,
        )

        result = send_alert("Test", "Message")

    assert secret not in caplog.text
    assert secret not in str(result)

    assert result == {
        "telegram": "failed: Exception",
        "email": "failed: Exception",
    }


def test_format_alert_redacts_sensitive_url():
    message = format_alert(
        "API Down",
        "https://example.com/api?token=secret123",
        "Connection Failed",
        1500,
    )

    assert "secret123" not in message
    assert "token=%2A%2A%2A" in message


def test_batch_alert_redacts_sensitive_urls(monkeypatch):
    captured = {}

    def mock_send_alert(subject, message):
        captured["message"] = message
        return {"telegram": "success", "email": "success"}

    monkeypatch.setattr(
        alert_manager,
        "send_alert",
        mock_send_alert,
    )

    alerts = [
        {
            "alert_type": "API Down",
            "url": "https://example.com?token=secret123",
            "status": "Failed",
            "response_time_ms": 1500,
        }
    ]

    create_and_send_batch_alert(alerts)

    assert "secret123" not in captured["message"]
    assert "token=%2A%2A%2A" in captured["message"]


def test_format_alert_redacts_sensitive_path_token():
    url = "https://example.com/api/token/secret-value"

    message = format_alert(
        "API_FAILURE",
        url,
        "failed",
        1200,
    )

    assert "secret-value" not in message
    assert "/api/token/***" in message
