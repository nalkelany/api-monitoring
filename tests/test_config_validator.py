import pytest

from app_configuration.config_validator import (
    validate_config,
    validate_config_structure,
)


def test_validate_config_structure_rejects_duplicate_urls():
    config = {
        "urls": [
            "https://example.com",
            "https://example.com",
        ]
    }

    with pytest.raises(ValueError, match="(?i)duplicate"):
        validate_config_structure(config)


@pytest.mark.parametrize(
    "key, value, error_message",
    [
        ("timeout", 0, "timeout must be"),
        ("timeout", -1, "timeout must be"),
        ("timeout", True, "timeout must be"),
        ("timeout", float("inf"), "timeout must be"),
        ("timeout", "5", "timeout must be"),
        ("timeout", None, "timeout must be"),
        ("timeout", float("nan"), "timeout must be"),
        ("slow_response_threshold_ms", "1000", "slow_response_threshold_ms must be"),
        ("slow_response_threshold_ms", None, "slow_response_threshold_ms must be"),
        (
            "slow_response_threshold_ms",
            float("nan"),
            "slow_response_threshold_ms must be",
        ),
        ("slow_response_threshold_ms", 0, "slow_response_threshold_ms must be"),
        ("slow_response_threshold_ms", -1, "slow_response_threshold_ms must be"),
        ("slow_response_threshold_ms", True, "slow_response_threshold_ms must be"),
        (
            "slow_response_threshold_ms",
            float("inf"),
            "slow_response_threshold_ms must be",
        ),
    ],
)
def test_validate_config_rejects_invalid_numbers(key, value, error_message):
    config = {key: value}

    with pytest.raises(ValueError, match=error_message):
        validate_config(config)


@pytest.mark.parametrize("config", [None, [], "invalid", 123])
def test_validate_config_rejects_non_dictionary(config):
    with pytest.raises(ValueError, match="dictionary"):
        validate_config(config)


def test_validate_config_uses_default_values():
    config = {}

    timeout, slow_threshold = validate_config(config)

    assert timeout == 2
    assert slow_threshold == 1000


def test_validate_config_accepts_valid_custom_values():
    config = {
        "timeout": 5,
        "slow_response_threshold_ms": 2000,
    }

    timeout, slow_threshold = validate_config(config)

    assert timeout == 5
    assert slow_threshold == 2000


@pytest.mark.parametrize(
    "config",
    [
        {"timeout": 0},
        {"timeout": -1},
        {"timeout": "2"},
        {"timeout": True},
        {"timeout": float("nan")},
        {"timeout": float("inf")},
        {"timeout": float("-inf")},
        {"timeout": 10**10000},
        {"slow_response_threshold_ms": 10**10000},
        {"slow_response_threshold_ms": float("nan")},
        {"slow_response_threshold_ms": float("inf")},
        {"slow_response_threshold_ms": float("-inf")},
        {"slow_response_threshold_ms": 0},
        {"slow_response_threshold_ms": -100},
        {"slow_response_threshold_ms": "1000"},
        {"slow_response_threshold_ms": False},
    ],
)
def test_validate_config_invalid_values(config):
    with pytest.raises(ValueError):
        validate_config(config)


@pytest.mark.parametrize(
    "config",
    [
        {},
        {"timeout": 5},
        {"slow_response_threshold_ms": 1000},
    ],
)
def test_validate_config_missing_keys(config):
    timeout, threshold = validate_config(config)

    assert timeout == 2 if "timeout" not in config else timeout == 5
    assert (
        threshold == 1000
        if "slow_response_threshold_ms" in config
        else threshold == 1000
    )
