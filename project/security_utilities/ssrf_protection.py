import ipaddress
import socket
from urllib.parse import urlparse

CLOUD_METADATA_IPS = {
    ipaddress.ip_address("169.254.169.254"),
    ipaddress.ip_address("169.254.170.2"),
    ipaddress.ip_address("168.63.129.16"),
    ipaddress.ip_address("fd00:ec2::254"),
}

CLOUD_METADATA_HOSTNAMES = {
    "metadata.google.internal",
    "metadata",
    "metadata.google",
}


def resolve_hostname(hostname):
    """Resolve a hostname and return its unique IP addresses."""

    try:
        addresses = socket.getaddrinfo(
            hostname,
            None,
            type=socket.SOCK_STREAM,
        )
    except OSError:
        raise ValueError("Hostname resolution failed.") from None

    resolved_ips = {ipaddress.ip_address(address[4][0]) for address in addresses}

    if not resolved_ips:
        raise ValueError("Hostname resolved to no IP addresses.")

    return resolved_ips


def validate_url_destination(url, security_config):
    """Validate all resolved destination IPs against the security policy.

    Returns:
        list[str]: Validated destination IP addresses.

    Raises:
        ValueError: If the destination is restricted or untrusted.
    """

    parsed_url = urlparse(url)
    hostname = parsed_url.hostname

    if not hostname:
        raise ValueError("URL has no hostname.")

    if hostname.lower().rstrip(".") in CLOUD_METADATA_HOSTNAMES:
        raise ValueError("Cloud metadata destinations are blocked.")

    try:
        literal_ip = ipaddress.ip_address(hostname)
        resolved_ips = {literal_ip}
    except ValueError:
        resolved_ips = resolve_hostname(hostname)

    trusted_networks = security_config["allowed_private_networks"]

    normalized_ips = set()

    for ip in resolved_ips:
        if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped:
            ip = ip.ipv4_mapped

        normalized_ips.add(ip)

        if ip in CLOUD_METADATA_IPS:
            raise ValueError("Cloud metadata destinations are blocked.")

        if ip.is_loopback:
            if not security_config["allow_loopback"]:
                raise ValueError("Loopback destinations are blocked.")
            continue

        if ip.is_link_local:
            if not security_config["allow_link_local"]:
                raise ValueError("Link-local destinations are blocked.")
            continue

        if ip.is_unspecified or ip.is_multicast or ip.is_reserved:
            raise ValueError("Destination IP is not trusted.")

        if ip.is_global:
            continue

        if security_config["allow_private_networks"] and any(
            ip in network for network in trusted_networks
        ):
            continue

        raise ValueError("Destination IP is not trusted.")

    return sorted(str(ip) for ip in normalized_ips)
