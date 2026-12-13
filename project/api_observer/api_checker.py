import logging
import time

import requests

from api_observer.response_time import calculate_response_time
from security_utilities.url_security import redact_url

logger = logging.getLogger(__name__)


def check_api(url, timeout=2):
    """Check an API endpoint and return its health status and response time.

    Args:
        url (str): API endpoint URL.
        timeout (int): Maximum request timeout in seconds.

    Returns:
        dict: Contains the redacted URL, HTTP status, result, and
        response time in milliseconds.
    """

    start_time = time.perf_counter()
    response = None
    safe_url = redact_url(url)

    try:
        response = requests.get(url, timeout=timeout)
        response.raise_for_status()

        result = "Healthy"
        status = response.status_code
        logger.info("API is healthy: %s | Status: %s", safe_url, status)

    except requests.exceptions.Timeout:
        result = "Timeout"
        status = None
        logger.warning("API request timed out: %s", safe_url)

    except requests.exceptions.HTTPError:
        result = "HTTP Error"
        status = response.status_code
        logger.error("HTTP error %s for URL: %s", status, safe_url)

    except requests.exceptions.ConnectionError:
        result = "Connection Failed"
        status = None
        logger.error("Connection failed for URL: %s", safe_url)

    except requests.exceptions.RequestException:
        result = "Request Failed"
        status = None
        logger.error("Request failed for URL: %s", safe_url)

    response_time_ms = calculate_response_time(start_time)

    return {
        "url": safe_url,
        "status": status,
        "result": result,
        "response_time_ms": response_time_ms,
    }
