import logging
import time

import requests
from security_utilities.secure_http import create_secure_session
from security_utilities.url_security import redact_url

from api_observer.response_time import calculate_response_time

logger = logging.getLogger(__name__)


def check_api(url, security_config, timeout=2):
    """Check an API endpoint and return its health status and response time."""

    start_time = time.perf_counter()
    response = None
    safe_url = redact_url(url)

    try:
        with (
            create_secure_session(security_config) as session,
            session.get(url, timeout=timeout) as response,
        ):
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

    except requests.exceptions.ConnectionError as error:
        result = "Connection Failed"
        status = None
        logger.error(
            "Connection failed for URL: %s | Error type: %s",
            safe_url,
            type(error).__name__,
        )

    except requests.exceptions.RequestException:
        result = "Request Failed"
        status = None
        logger.error("Request failed for URL: %s", safe_url)

    except ValueError as error:
        result = "Request Failed"
        status = None
        logger.warning(
            "API request rejected by security validation: %s | Reason: %s",
            safe_url,
            error,
        )

    response_time_ms = calculate_response_time(start_time)

    return {
        "url": safe_url,
        "status": status,
        "result": result,
        "response_time_ms": response_time_ms,
    }
