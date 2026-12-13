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
