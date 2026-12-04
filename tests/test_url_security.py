from security_utilities.url_security import redact_url, hash_url


def test_redact_url():
    url = (
        "https://example.com/api?"
        "api_key=12345&token=abcdef&password=secret123&"
        "region=eu"
    )

    result = redact_url(url)

    assert "api_key=%2A%2A%2A" in result
    assert "token=%2A%2A%2A" in result
    assert "password=%2A%2A%2A" in result
    assert "region=eu" in result

    assert "12345" not in result
    assert "abcdef" not in result
    assert "secret123" not in result


def test_hash_url():
    url = "https://example.com/api?token=secret123"

    result = hash_url(url)

    assert isinstance(result, str)
    assert len(result) == 64
    assert result == hash_url(url)
    assert "secret123" not in result


def test_redact_url_credentials_and_fragment():
    url = (
        "https://admin:secret123@example.com/api"
        "?token=abc123#region?access_token=xyz789"
    )

    result = redact_url(url)

    assert "admin" not in result
    assert "secret123" not in result
    assert "abc123" not in result
    assert "xyz789" not in result
    assert "example.com" in result
    assert "token=%2A%2A%2A" in result
    assert result.endswith("#***")
