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
    with pytest.raises(TypeError, match="dictionary"):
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
    assert threshold == 1000


from app_configuration.config_validator import validate_security_config


def test_validate_security_config_uses_safe_defaults():
    result = validate_security_config({})

    assert result["allow_private_networks"] is False
    assert result["allowed_private_networks"] == []
    assert result["allow_loopback"] is False
    assert result["allow_link_local"] is False
    assert result["allow_redirects"] is False


def test_validate_security_config_accepts_valid_networks():
    config = {
        "security": {
            "allow_private_networks": True,
            "allowed_private_networks": [
                "192.168.1.0/24",
                "10.0.0.0/24",
                "fd00::/8",
            ],
        }
    }

    result = validate_security_config(config)

    assert len(result["allowed_private_networks"]) == 3


def test_validate_security_config_rejects_invalid_security_type():
    with pytest.raises(TypeError, match="dictionary"):
        validate_security_config({"security": []})


@pytest.mark.parametrize(
    "value",
    ["true", 1, None, [], {}],
)
def test_validate_security_config_rejects_non_boolean_flags(value):
    config = {"security": {"allow_private_networks": value}}

    with pytest.raises(TypeError, match="boolean"):
        validate_security_config(config)


def test_validate_security_config_rejects_invalid_network():
    config = {"security": {"allowed_private_networks": ["192.168.1.999/24"]}}

    with pytest.raises(ValueError, match="CIDR"):
        validate_security_config(config)


def test_validate_security_config_rejects_duplicate_networks():
    config = {
        "security": {
            "allowed_private_networks": [
                "192.168.1.0/24",
                "192.168.1.0/24",
            ]
        }
    }

    with pytest.raises(ValueError, match="Duplicate"):
        validate_security_config(config)


@pytest.mark.parametrize(
    "network",
    [
        "8.8.8.0/24",
        "127.0.0.0/8",
        "169.254.0.0/16",
        "224.0.0.0/4",
    ],
)
def test_validate_security_config_rejects_untrusted_network_ranges(network):
    config = {"security": {"allowed_private_networks": [network]}}

    with pytest.raises(ValueError, match="RFC1918 or IPv6 ULA"):
        validate_security_config(config)


@pytest.mark.parametrize(
    "network",
    [
        "192.168.1.0/24",
        "fd00::/8",
    ],
)
def test_validate_security_config_accepts_trusted_network_ranges(network):
    config = {"security": {"allowed_private_networks": [network]}}

    result = validate_security_config(config)

    assert len(result["allowed_private_networks"]) == 1


def test_validate_security_config_rejects_non_list_networks():
    config = {"security": {"allowed_private_networks": "192.168.1.0/24"}}

    with pytest.raises(TypeError, match="must be a list"):
        validate_security_config(config)
