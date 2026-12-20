import ipaddress
from unittest.mock import patch

import pytest
from security_utilities.ssrf_protection import (
    resolve_hostname,
    validate_url_destination,
)

SECURITY_CONFIG = {
    "allow_private_networks": False,
    "allowed_private_networks": [],
    "allow_loopback": False,
    "allow_link_local": False,
    "allow_redirects": False,
}


@pytest.fixture
def security_config():
    return {
        "allow_private_networks": True,
        "allowed_private_networks": [
            ipaddress.ip_network("192.168.1.0/24"),
            ipaddress.ip_network("10.0.0.0/24"),
        ],
        "allow_loopback": False,
        "allow_link_local": False,
        "block_cloud_metadata": True,
        "allow_redirects": False,
    }


def test_accepts_public_ip(security_config):
    result = validate_url_destination(
        "https://8.8.8.8",
        security_config,
    )

    assert result == ["8.8.8.8"]


def test_accepts_trusted_private_ip(security_config):
    result = validate_url_destination(
        "http://192.168.1.20",
        security_config,
    )

    assert result == ["192.168.1.20"]


def test_rejects_untrusted_private_ip(security_config):
    with pytest.raises(ValueError, match="not trusted"):
        validate_url_destination(
            "http://192.168.2.20",
            security_config,
        )


def test_rejects_loopback(security_config):
    with pytest.raises(ValueError, match="Loopback"):
        validate_url_destination(
            "http://127.0.0.1",
            security_config,
        )


def test_rejects_link_local(security_config):
    with pytest.raises(ValueError, match="Link-local"):
        validate_url_destination(
            "http://169.254.10.10",
            security_config,
        )


def test_rejects_cloud_metadata_ip(security_config):
    with pytest.raises(ValueError, match="metadata"):
        validate_url_destination(
            "http://169.254.169.254",
            security_config,
        )


def test_accepts_public_hostname(security_config):
    with patch(
        "security_utilities.ssrf_protection.resolve_hostname",
        return_value={ipaddress.ip_address("93.184.216.34")},
    ):
        result = validate_url_destination(
            "https://example.com",
            security_config,
        )

    assert result == ["93.184.216.34"]


def test_rejects_hostname_with_mixed_public_and_private_ips(
    security_config,
):
    with patch(
        "security_utilities.ssrf_protection.resolve_hostname",
        return_value={
            ipaddress.ip_address("93.184.216.34"),
            ipaddress.ip_address("192.168.2.20"),
        },
    ), pytest.raises(ValueError, match="not trusted"):
        validate_url_destination(
            "https://example.com",
            security_config,
        )


def test_resolve_hostname_failure():
    with patch(
        "security_utilities.ssrf_protection.socket.getaddrinfo",
        side_effect=OSError("DNS failure"),
    ), pytest.raises(ValueError, match="resolution failed"):
        resolve_hostname("invalid.example")


def test_accepts_trusted_ipv6_network(security_config):
    security_config["allowed_private_networks"].append(ipaddress.ip_network("fd00::/8"))

    result = validate_url_destination(
        "http://[fd00::10]",
        security_config,
    )

    assert result == ["fd00::10"]


def test_rejects_untrusted_ipv6_network(security_config):
    with pytest.raises(ValueError, match="not trusted"):
        validate_url_destination(
            "http://[fd01::10]",
            security_config,
        )


def test_rejects_metadata_hostname(security_config):
    with pytest.raises(ValueError, match="metadata"):
        validate_url_destination(
            "http://metadata.google.internal",
            security_config,
        )


def test_rejects_ipv4_mapped_ipv6_metadata_address(security_config):
    with pytest.raises(ValueError, match="metadata"):
        validate_url_destination(
            "http://[::ffff:169.254.169.254]",
            security_config,
        )


def test_blocks_metadata_even_when_config_flag_is_false(security_config):
    security_config["block_cloud_metadata"] = False

    with pytest.raises(ValueError, match="metadata"):
        validate_url_destination(
            "http://169.254.169.254",
            security_config,
        )


@pytest.mark.parametrize(
    "url",
    [
        "http://0.0.0.0",
        "http://100.64.0.1",
        "http://192.0.2.1",
        "http://224.0.0.1",
        "http://240.0.0.1",
        "http://[::]",
        "http://[ff02::1]",
    ],
)
def test_rejects_special_purpose_ip_addresses(security_config, url):
    with pytest.raises(ValueError, match="not trusted"):
        validate_url_destination(url, security_config)


@pytest.mark.parametrize(
    "url",
    [
        "http://[::ffff:127.0.0.1]",
        "http://[::ffff:169.254.10.10]",
        "http://[::ffff:192.168.2.20]",
    ],
)
def test_rejects_mapped_ipv6_restricted_addresses(security_config, url):
    with pytest.raises(ValueError):
        validate_url_destination(url, security_config)


def test_resolve_hostname_returns_no_addresses(monkeypatch):
    monkeypatch.setattr(
        "security_utilities.ssrf_protection.socket.getaddrinfo",
        lambda *args, **kwargs: [],
    )

    with pytest.raises(
        ValueError,
        match="Hostname resolved to no IP addresses.",
    ):
        resolve_hostname("empty.example.com")


def test_validate_url_destination_without_hostname():
    with pytest.raises(ValueError, match="URL has no hostname."):
        validate_url_destination(
            "https://",
            {
                "allow_private_networks": False,
                "allow_loopback": False,
                "allow_link_local": False,
                "allow_redirects": False,
                "allowed_private_networks": [],
            },
        )


def test_validate_url_destination_allows_loopback_when_enabled():
    security_config = SECURITY_CONFIG.copy()
    security_config["allow_loopback"] = True

    result = validate_url_destination(
        "http://127.0.0.1",
        security_config,
    )

    assert result == ["127.0.0.1"]


def test_validate_url_destination_allows_link_local_when_enabled():
    security_config = SECURITY_CONFIG.copy()
    security_config["allow_link_local"] = True

    result = validate_url_destination(
        "http://169.254.1.1",
        security_config,
    )

    assert result == ["169.254.1.1"]


def test_resolve_hostname_returns_resolved_ips(monkeypatch):
    monkeypatch.setattr(
        "security_utilities.ssrf_protection.socket.getaddrinfo",
        lambda *args, **kwargs: [
            (None, None, None, None, ("93.184.216.34", 0)),
            (None, None, None, None, ("1.1.1.1", 0)),
        ],
    )

    result = resolve_hostname("example.com")

    assert result == {
        ipaddress.ip_address("93.184.216.34"),
        ipaddress.ip_address("1.1.1.1"),
    }


def test_rejects_aws_ipv6_metadata_ip_even_when_trusted(security_config):
    security_config["allowed_private_networks"].append(ipaddress.ip_network("fd00::/8"))

    with pytest.raises(ValueError, match="metadata"):
        validate_url_destination(
            "http://[fd00:ec2::254]",
            security_config,
        )
