from unittest.mock import patch

import pytest

from app_configuration.url_validator import is_valid_url


@pytest.mark.parametrize(
    "url, expected",
    [
        ("https://example.com", True),
        ("http://example.com/path", True),
        ("ftp://example.com", False),
        ("https://", False),
        ("https:// example.com", False),
        ("", False),
        (None, False),
        (123, False),
    ],
)
def test_is_valid_url(url, expected):
    assert is_valid_url(url) is expected


def test_is_valid_url_value_error():
    with patch(
        "app_configuration.url_validator.urlparse",
        side_effect=ValueError("Invalid URL"),
    ):
        assert is_valid_url("https://example.com") is False


def test_is_valid_url_invalid_port():
    assert is_valid_url("https://example.com:99999") is False


def test_is_valid_url_port_validation():
    assert is_valid_url("https://example.com:abc") is False
    assert is_valid_url("https://example.com:0") is False
    assert is_valid_url("https://example.com:8080") is True
