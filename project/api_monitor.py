import json
import logging
import os
from datetime import UTC, datetime
from pathlib import Path

from api_observer.api_checker import check_api
from api_observer.report_generator import generate_report
from app_configuration.config_loader import load_config
from app_configuration.config_validator import (
    validate_config,
    validate_config_structure,
    validate_security_config,
)
from app_configuration.url_validator import is_valid_url
from data_persistence.json_storage import save_json_atomic
from notification_engine.alert_manager import create_and_send_batch_alert
from runtime_state import state_manager
from runtime_state.state_transitions import process_state_transition
from security_utilities.url_security import redact_url
from system_observability.logging_setup import setup_logging

logger = logging.getLogger(__name__)

PROJECT_DIR = Path(__file__).resolve().parent
BASE_DIR = PROJECT_DIR.parent
DATA_DIR = BASE_DIR / "local_data"

config_path = Path(os.getenv("API_MONITOR_CONFIG", PROJECT_DIR / "config.json"))
report_path = DATA_DIR / "reports" / "api_report.json"
states_path = DATA_DIR / "runtime" / "api_states.json"
performance_states_path = DATA_DIR / "runtime" / "api_performance_states.json"

VALID_API_STATES = {
    "Healthy",
    "Timeout",
    "HTTP Error",
    "Connection Failed",
    "Request Failed",
}


def load_api_states():
    """Load persisted API states, returning an empty dictionary if unavailable."""

    return state_manager.load_api_states(
        states_path,
        VALID_API_STATES,
    )


def load_performance_states():
    """Load persisted API performance states."""

    return state_manager.load_performance_states(
        performance_states_path,
    )


def save_performance_states(states):
    """Persist the current API performance states."""

    state_manager.save_performance_states(
        performance_states_path,
        states,
    )


def save_api_states(states):
    """Persist the current API availability states."""

    state_manager.save_api_states(
        states_path,
        states,
    )


def process_alerts(
    alerts,
    api_states,
    performance_states,
    notifications_enabled=True,
):
    """Send batch alerts and persist states according to delivery results."""

    if not alerts or not notifications_enabled:
        if alerts and not notifications_enabled:
            logger.info("Notifications are disabled. Skipping alert delivery.")

        save_api_states(api_states)
        save_performance_states(performance_states)
        return

    try:
        alert_results = create_and_send_batch_alert(alerts)

    except Exception:
        logger.exception("Unexpected error while sending batch alerts.")
        return

    logger.info("Batch alert results: %s", alert_results)

    delivery_success = any(result == "success" for result in alert_results.values())

    if delivery_success:
        save_api_states(api_states)
        save_performance_states(performance_states)
    else:
        logger.error("All alert channels failed. States were not saved.")


def validate_notification_config(config):
    """Validate notification configuration."""

    notifications = config.get("notifications", {})

    if not isinstance(notifications, dict):
        raise TypeError("'notifications' must be an object.")

    enabled = notifications.get("enabled", True)

    if not isinstance(enabled, bool):
        raise TypeError("'notifications.enabled' must be a boolean.")

    return enabled


def load_monitoring_config():
    """Load and validate monitoring configuration.

    Returns:
        tuple | None: URLs, timeout, and slow-response threshold,
        or None if configuration loading or validation fails.
    """

    try:
        config_file = Path(os.getenv("API_MONITOR_CONFIG", config_path))
        config = load_config(config_file)
        urls = validate_config_structure(config)
        security_config = validate_security_config(config)
        notifications_enabled = validate_notification_config(config)

    except FileNotFoundError:
        logger.error("config.json not found.")
        return None

    except OSError as error:
        logger.error("Failed to access config.json: %s", error)
        return None

    except json.JSONDecodeError:
        logger.error("config.json contains invalid JSON.")
        return None

    except (ValueError, TypeError) as error:
        logger.error(str(error))
        return None

    try:
        timeout, slow_response_threshold_ms = validate_config(config)

    except (ValueError, TypeError) as error:
        logger.error("%s", error)
        return None

    return (
        urls,
        timeout,
        slow_response_threshold_ms,
        security_config,
        notifications_enabled,
    )


def run_monitoring_cycle(
    urls,
    timeout,
    slow_response_threshold_ms,
    security_config,
):
    """Check configured APIs and collect state transitions and alerts."""

    api_states = load_api_states()
    performance_states = load_performance_states()

    results = []
    alerts = []

    for url in urls:
        result = check_api(url, security_config, timeout)
        results.append(result)

        alerts.extend(
            process_state_transition(
                url,
                result,
                api_states,
                performance_states,
                slow_response_threshold_ms,
            )
        )

        logger.info(
            "%s | Status: %s | Response Time: %s ms | URL: %s",
            result["result"],
            result["status"],
            result.get("response_time_ms", "N/A"),
            redact_url(result["url"]),
        )

    return results, alerts, api_states, performance_states


def generate_and_save_report(results, slow_response_threshold_ms):
    """Generate and persist the monitoring report.

    Returns:
        bool: True if the report was saved successfully, otherwise False.
    """

    summary = generate_report(results, slow_response_threshold_ms)

    logger.info("Monitoring Summary: %s", summary)

    report = {
        "timestamp": datetime.now(UTC).isoformat(),
        "results": results,
        "summary": summary,
    }

    try:
        save_json_atomic(report_path, report)
        logger.info("Report saved successfully: %s", report_path)

    except OSError:
        logger.exception("Failed to save API report")
        return False

    return True


def main():
    """Execute one complete API monitoring cycle.

    Returns:
        int: 0 on success, or 1 if configuration or report saving fails.
    """

    logger.info("Starting API Monitoring...")

    config_data = load_monitoring_config()

    if config_data is None:
        return 1

    (
        urls,
        timeout,
        slow_response_threshold_ms,
        security_config,
        notifications_enabled,
    ) = config_data

    for url in urls:
        if not is_valid_url(url):
            logger.error("Invalid URL configured: %s", redact_url(url))
            return 1

    results, alerts, api_states, performance_states = run_monitoring_cycle(
        urls,
        timeout,
        slow_response_threshold_ms,
        security_config,
    )

    process_alerts(
        alerts,
        api_states,
        performance_states,
        notifications_enabled,
    )

    report_saved = generate_and_save_report(
        results,
        slow_response_threshold_ms,
    )

    return 0 if report_saved else 1


if __name__ == "__main__":
    setup_logging()
    raise SystemExit(main())
