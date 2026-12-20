from unittest.mock import MagicMock, Mock, patch

import requests
from api_observer.api_checker import check_api

SECURITY_CONFIG = {
    "allow_private_networks": False,
    "allowed_private_networks": [],
    "allow_loopback": False,
    "allow_link_local": False,
    "allow_redirects": False,
}


def test_check_api_healthy():
    mock_response = MagicMock()
    mock_response.status_code = 200
    mock_response.__enter__.return_value = mock_response

    mock_session = MagicMock()
    mock_session.__enter__.return_value = mock_session
    mock_session.get.return_value = mock_response

    with patch(
        "api_observer.api_checker.create_secure_session",
        return_value=mock_session,
    ):
        result = check_api("https://example.com", SECURITY_CONFIG)

    assert result["url"] == "https://example.com"
    assert result["status"] == 200
    assert result["result"] == "Healthy"
    assert isinstance(result["response_time_ms"], (int, float))
    assert result["response_time_ms"] >= 0


def test_check_api_http_error():
    mock_response = MagicMock()
    mock_response.status_code = 404
    mock_response.raise_for_status.side_effect = requests.exceptions.HTTPError()
    mock_response.__enter__.return_value = mock_response

    mock_session = MagicMock()
    mock_session.__enter__.return_value = mock_session
    mock_session.get.return_value = mock_response

    with patch(
        "api_observer.api_checker.create_secure_session",
        return_value=mock_session,
    ):
        result = check_api(
            "https://example.com/missing",
            SECURITY_CONFIG,
        )

    assert result["url"] == "https://example.com/missing"
    assert result["status"] == 404
    assert result["result"] == "HTTP Error"
    assert isinstance(result["response_time_ms"], (int, float))
    assert result["response_time_ms"] >= 0


def test_check_api_timeout():
    mock_session = MagicMock()
    mock_session.__enter__.return_value = mock_session
    mock_session.get.side_effect = requests.exceptions.Timeout

    with patch(
        "api_observer.api_checker.create_secure_session",
        return_value=mock_session,
    ):
        result = check_api(
            "https://example.com/slow",
            SECURITY_CONFIG,
        )

    assert result["url"] == "https://example.com/slow"
    assert result["status"] is None
    assert result["result"] == "Timeout"
    assert isinstance(result["response_time_ms"], (int, float))
    assert result["response_time_ms"] >= 0


def test_check_api_connection_error():
    mock_session = MagicMock()
    mock_session.__enter__.return_value = mock_session
    mock_session.get.side_effect = requests.exceptions.ConnectionError

    with patch(
        "api_observer.api_checker.create_secure_session",
        return_value=mock_session,
    ):
        result = check_api(
            "https://example.com/unreachable",
            SECURITY_CONFIG,
        )

    assert result["url"] == "https://example.com/unreachable"
    assert result["status"] is None
    assert result["result"] == "Connection Failed"
    assert isinstance(result["response_time_ms"], (int, float))
    assert result["response_time_ms"] >= 0


def test_check_api_request_failed():
    mock_session = MagicMock()
    mock_session.__enter__.return_value = mock_session
    mock_session.get.side_effect = requests.exceptions.RequestException

    with patch(
        "api_observer.api_checker.create_secure_session",
        return_value=mock_session,
    ):
        result = check_api(
            "https://example.com/request-error",
            SECURITY_CONFIG,
        )

    assert result["url"] == "https://example.com/request-error"
    assert result["status"] is None
    assert result["result"] == "Request Failed"
    assert isinstance(result["response_time_ms"], (int, float))
    assert result["response_time_ms"] >= 0


def test_check_api_security_validation_failed():
    mock_session = Mock()
    mock_session.__enter__ = Mock(return_value=mock_session)
    mock_session.__exit__ = Mock(return_value=False)
    mock_session.get.side_effect = ValueError(
        "Cloud metadata destinations are blocked."
    )

    with patch(
        "api_observer.api_checker.create_secure_session",
        return_value=mock_session,
    ):
        result = check_api(
            "http://169.254.169.254/latest/meta-data",
            SECURITY_CONFIG,
        )

    assert result["status"] is None
    assert result["result"] == "Request Failed"
    assert result["url"] == "http://169.254.169.254/latest/meta-data"
