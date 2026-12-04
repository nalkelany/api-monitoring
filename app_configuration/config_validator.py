import math


def is_valid_number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False

    try:
        return math.isfinite(value) and value > 0
    except OverflowError:
        return False


def validate_config(config):
    if not isinstance(config, dict):
        raise ValueError("Configuration error: config must be a dictionary.")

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
    if not isinstance(config, dict):
        raise ValueError("Configuration root must be a JSON object.")

    if "urls" not in config:
        raise ValueError("'urls' key is missing from config.json.")

    urls = config["urls"]

    if not isinstance(urls, list):
        raise ValueError("'urls' must be a list.")

    if not urls:
        raise ValueError("No URLs configured in config.json.")

    if not all(isinstance(url, str) for url in urls):
        raise ValueError("All URLs must be strings.")

    if len(urls) != len(set(urls)):
        raise ValueError("Duplicate URLs found in config.json.")

    return urls
