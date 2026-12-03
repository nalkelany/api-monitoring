import logging
import time
import requests

from security_utilities.url_security import redact_url
from api_observer.response_time import calculate_response_time


def check_api(url, timeout=2):
    start_time = time.perf_counter()
    response = None
    safe_url = redact_url(url)

    try:
        response = requests.get(url, timeout=timeout)
        response.raise_for_status()

        result = "Healthy"
        status = response.status_code
        logging.info("API is healthy: %s | Status: %s", safe_url, status)

    except requests.exceptions.Timeout:
        result = "Timeout"
        status = None
        logging.warning("API request timed out: %s", safe_url)

    except requests.exceptions.HTTPError:
        result = "HTTP Error"
        status = response.status_code
        logging.error("HTTP error %s for URL: %s", status, safe_url)

    except requests.exceptions.ConnectionError:
        result = "Connection Failed"
        status = None
        logging.error("Connection failed for URL: %s", safe_url)

    except requests.exceptions.RequestException:
        result = "Request Failed"
        status = None
        logging.error("Request failed for URL: %s", safe_url)

    response_time_ms = calculate_response_time(start_time)

    return {
        "url": safe_url,
        "status": status,
        "result": result,
        "response_time_ms": response_time_ms,
    }
