import runpy
import smtplib
from pathlib import Path

import pytest
from notification_engine.email_alert import send_email_alert


def test_send_email_alert_missing_credentials(monkeypatch):
    monkeypatch.delenv("YANDEX_EMAIL", raising=False)
    monkeypatch.delenv("YANDEX_APP_PASSWORD", raising=False)

    with pytest.raises(ValueError, match="Email credentials are missing."):
        send_email_alert("Test Subject", "Test Message")


def test_send_email_alert_success(monkeypatch):
    monkeypatch.setenv("YANDEX_EMAIL", "test@yandex.com")
    monkeypatch.setenv("YANDEX_APP_PASSWORD", "test-password")

    class MockSMTP:
        def __init__(self, host, port, timeout):
            assert host == "smtp.yandex.com"
            assert port == 465
            assert timeout == 10

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def login(self, email, password):
            assert email == "test@yandex.com"
            assert password == "test-password"

        def send_message(self, email):
            assert email["From"] == "test@yandex.com"
            assert email["To"] == "test@yandex.com"
            assert email["Subject"] == "Test Subject"
            assert email.get_content().strip() == "Test Message"

    monkeypatch.setattr("notification_engine.email_alert.smtplib.SMTP_SSL", MockSMTP)

    result = send_email_alert("Test Subject", "Test Message")

    assert result is True


def test_send_email_alert_smtp_login_failure(monkeypatch):
    monkeypatch.setenv("YANDEX_EMAIL", "test@yandex.com")
    monkeypatch.setenv("YANDEX_APP_PASSWORD", "wrong-password")

    class MockSMTP:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def login(self, email, password):
            raise smtplib.SMTPAuthenticationError(535, b"Authentication failed")

    monkeypatch.setattr("notification_engine.email_alert.smtplib.SMTP_SSL", MockSMTP)

    with pytest.raises(smtplib.SMTPAuthenticationError):
        send_email_alert("Test Subject", "Test Message")


def test_send_email_alert_connection_error(monkeypatch):
    monkeypatch.setenv("YANDEX_EMAIL", "test@yandex.com")
    monkeypatch.setenv("YANDEX_APP_PASSWORD", "test-password")

    def mock_smtp(*args, **kwargs):
        raise OSError("Connection failed")

    monkeypatch.setattr("notification_engine.email_alert.smtplib.SMTP_SSL", mock_smtp)

    with pytest.raises(OSError, match="Connection failed"):
        send_email_alert("Test Subject", "Test Message")


def test_send_email_alert_timeout(monkeypatch):
    monkeypatch.setenv("YANDEX_EMAIL", "test@yandex.com")
    monkeypatch.setenv("YANDEX_APP_PASSWORD", "test-password")

    def mock_smtp(*args, **kwargs):
        raise TimeoutError("Connection timed out")

    monkeypatch.setattr("notification_engine.email_alert.smtplib.SMTP_SSL", mock_smtp)

    with pytest.raises(TimeoutError, match="Connection timed out"):
        send_email_alert("Test Subject", "Test Message")


def test_send_email_alert_send_message_failure(monkeypatch):
    monkeypatch.setenv("YANDEX_EMAIL", "test@yandex.com")
    monkeypatch.setenv("YANDEX_APP_PASSWORD", "test-password")

    class MockSMTP:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def login(self, email, password):
            pass

        def send_message(self, email):
            raise smtplib.SMTPException("Message sending failed")

    monkeypatch.setattr("notification_engine.email_alert.smtplib.SMTP_SSL", MockSMTP)

    with pytest.raises(smtplib.SMTPException, match="Message sending failed"):
        send_email_alert("Test Subject", "Test Message")


def test_email_alert_main_execution(monkeypatch, capsys):
    monkeypatch.setenv("YANDEX_EMAIL", "test@yandex.com")
    monkeypatch.setenv("YANDEX_APP_PASSWORD", "test-password")

    class MockSMTP:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def login(self, *args):
            pass

        def send_message(self, email):
            assert email["Subject"] == "API Monitoring Test"

    monkeypatch.setattr("smtplib.SMTP_SSL", MockSMTP)

    module_path = (
        Path(__file__).resolve().parents[2]
        / "project"
        / "notification_engine"
        / "email_alert.py"
    )

    runpy.run_path(str(module_path), run_name="__main__")

    captured = capsys.readouterr()
    assert "Email alert sent successfully." in captured.out
