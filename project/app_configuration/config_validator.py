import ipaddress
import math


def is_valid_number(value):
    """Check whether a value is a finite positive number.

    Args:
        value (int | float): Value to validate.

    Returns:
        bool: True if the value is finite and positive, otherwise False.
    """

    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False

    try:
        return math.isfinite(value) and value > 0
    except OverflowError:
        return False


def validate_security_config(config):
    """Validate security settings and trusted private network ranges."""

    security = config.get("security", {})

    if not isinstance(security, dict):
        raise TypeError("Security configuration must be a dictionary.")

    boolean_settings = {
        "allow_private_networks": False,
        "allow_loopback": False,
        "allow_link_local": False,
        "allow_redirects": False,
    }

    for key, default in boolean_settings.items():
        value = security.get(key, default)

        if not isinstance(value, bool):
            raise TypeError(f"Security setting '{key}' must be a boolean.")

    networks = security.get("allowed_private_networks", [])

    if not isinstance(networks, list):
        raise TypeError("allowed_private_networks must be a list.")

    try:
        parsed_networks = [
            ipaddress.ip_network(network, strict=True) for network in networks
        ]
    except (ValueError, TypeError):
        raise ValueError(
            "allowed_private_networks contains an invalid CIDR range."
        ) from None

    trusted_private_ranges = [
        ipaddress.ip_network("10.0.0.0/8"),
        ipaddress.ip_network("172.16.0.0/12"),
        ipaddress.ip_network("192.168.0.0/16"),
        ipaddress.ip_network("fc00::/7"),
    ]

    if any(
        not any(
            network.version == trusted.version and network.subnet_of(trusted)
            for trusted in trusted_private_ranges
        )
        for network in parsed_networks
    ):
        raise ValueError(
            "allowed_private_networks must contain only RFC1918 or IPv6 ULA ranges."
        )

    if len(parsed_networks) != len(set(parsed_networks)):
        raise ValueError("Duplicate private network ranges found.")

    return {
        key: security.get(key, default) for key, default in boolean_settings.items()
    } | {
        "allowed_private_networks": parsed_networks,
    }


def validate_config(config):
    """Validate monitoring configuration values.

    Args:
        config (dict): Configuration dictionary.

    Returns:
        tuple: Validated timeout and slow-response threshold.

    Raises:
        TypeError: If config is not a dictionary.
        ValueError: If a configuration value is invalid.
    """

    if not isinstance(config, dict):
        raise TypeError("Configuration error: config must be a dictionary.")

    timeout = config.get("timeout", 2)
    slow_threshold = config.get("slow_response_threshold_ms", 1000)

    if not is_valid_number(timeout):
        raise ValueError("Configuration error: timeout must be a positive number.")

    if not is_valid_number(slow_threshold):
        raise ValueError(
            "Configuration error: slow_response_threshold_ms must be a positive number."
        )

    return timeout, slow_threshold


def validate_config_structure(config):
    """Validate the structure and contents of the monitoring configuration.

    Args:
        config (dict): Configuration dictionary containing URLs.

    Returns:
        list: Validated list of URLs.

    Raises:
        TypeError: If the configuration or URLs have invalid types.
        ValueError: If URLs are missing, empty, or duplicated.
    """

    if not isinstance(config, dict):
        raise TypeError("Configuration root must be a JSON object.")

    if "urls" not in config:
        raise ValueError("'urls' key is missing from config.json.")

    urls = config["urls"]

    if not isinstance(urls, list):
        raise TypeError("'urls' must be a list.")

    if not urls:
        raise ValueError("No URLs configured in config.json.")

    if not all(isinstance(url, str) for url in urls):
        raise TypeError("All URLs must be strings.")

    if len(urls) != len(set(urls)):
        raise ValueError("Duplicate URLs found in config.json.")

    return urls
