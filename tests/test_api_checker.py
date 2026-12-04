import requests
import pytest

from unittest.mock import Mock, patch
from api_observer.api_checker import check_api


def test_check_api_healthy():
    mock_response = Mock()
    mock_response.status_code = 200

    with patch("api_observer.api_checker.requests.get", return_value=mock_response):
        result = check_api("https://example.com")

    assert result["url"] == "https://example.com"
    assert result["status"] == 200
    assert result["result"] == "Healthy"
    assert isinstance(result["response_time_ms"], (int, float))
    assert result["response_time_ms"] >= 0


def test_check_api_http_error():
    mock_response = Mock()
    mock_response.status_code = 404
    mock_response.raise_for_status.side_effect = requests.exceptions.HTTPError()

    with patch("api_observer.api_checker.requests.get", return_value=mock_response):
        result = check_api("https://example.com/missing")

    assert result["url"] == "https://example.com/missing"
    assert result["status"] == 404
    assert result["result"] == "HTTP Error"
    assert isinstance(result["response_time_ms"], (int, float))
    assert result["response_time_ms"] >= 0


def test_check_api_timeout():
    with patch(
        "api_observer.api_checker.requests.get",
        side_effect=requests.exceptions.Timeout,
    ):
        result = check_api("https://example.com/slow")

    assert result["url"] == "https://example.com/slow"
    assert result["status"] is None
    assert result["result"] == "Timeout"
    assert isinstance(result["response_time_ms"], (int, float))
    assert result["response_time_ms"] >= 0


def test_check_api_connection_error():
    with patch(
        "api_observer.api_checker.requests.get",
        side_effect=requests.exceptions.ConnectionError,
    ):
        result = check_api("https://example.com/unreachable")

    assert result["url"] == "https://example.com/unreachable"
    assert result["status"] is None
    assert result["result"] == "Connection Failed"
    assert isinstance(result["response_time_ms"], (int, float))
    assert result["response_time_ms"] >= 0


def test_check_api_request_failed():
    with patch(
        "api_observer.api_checker.requests.get",
        side_effect=requests.exceptions.RequestException,
    ):
        result = check_api("https://example.com/request-error")

    assert result["url"] == "https://example.com/request-error"
    assert result["status"] is None
    assert result["result"] == "Request Failed"
    assert isinstance(result["response_time_ms"], (int, float))
    assert result["response_time_ms"] >= 0
