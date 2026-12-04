import requests
import os
import json
import logging
from pathlib import Path
from datetime import datetime, timezone
from api_observer.report_generator import generate_report
from api_observer.api_checker import check_api
from app_configuration.config_loader import load_config
from app_configuration.config_validator import (
    validate_config,
    validate_config_structure,
)
from app_configuration.url_validator import is_valid_url
from data_persistence.json_storage import save_json_atomic
from notification_engine.alert_manager import create_and_send_batch_alert
from runtime_state import state_manager
from runtime_state.state_transitions import process_state_transition
from security_utilities.url_security import hash_url, redact_url
from system_observability.logging_setup import setup_logging

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"

config_path = BASE_DIR / "config.json"
report_path = DATA_DIR / "api_report.json"
states_path = DATA_DIR / "api_states.json"
performance_states_path = DATA_DIR / "api_performance_states.json"

VALID_API_STATES = {
    "Healthy",
    "Timeout",
    "HTTP Error",
    "Connection Failed",
    "Request Failed",
}


def load_api_states():
    return state_manager.load_api_states(
        states_path,
        VALID_API_STATES,
    )


def load_performance_states():
    return state_manager.load_performance_states(
        performance_states_path,
    )


def save_performance_states(states):
    state_manager.save_performance_states(
        performance_states_path,
        states,
    )


def save_api_states(states):
    state_manager.save_api_states(
        states_path,
        states,
    )


def process_alerts(alerts, api_states, performance_states):

    if alerts:
        try:
            alert_results = create_and_send_batch_alert(alerts)

        except Exception:
            logging.exception("Unexpected error while sending batch alerts.")
            return

        logging.info("Batch alert results: %s", alert_results)

        delivery_success = any(result == "success" for result in alert_results.values())

        if delivery_success:
            save_api_states(api_states)
            save_performance_states(performance_states)

        else:
            logging.error("All alert channels failed. States were not saved.")

    else:
        save_api_states(api_states)
        save_performance_states(performance_states)


def load_monitoring_config():
    try:
        config = load_config(config_path)
        urls = validate_config_structure(config)

    except FileNotFoundError:
        logging.error("config.json not found.")
        return None

    except OSError as error:
        logging.error("Failed to access config.json: %s", error)
        return None

    except json.JSONDecodeError:
        logging.error("config.json contains invalid JSON.")
        return None

    except ValueError as error:
        logging.error(str(error))
        return None

    try:
        timeout, slow_response_threshold_ms = validate_config(config)

    except ValueError as error:
        logging.error("%s", error)
        return None

    return urls, timeout, slow_response_threshold_ms


def run_monitoring_cycle(urls, timeout, slow_response_threshold_ms):
    api_states = load_api_states()
    performance_states = load_performance_states()

    results = []
    alerts = []

    for url in urls:
        result = check_api(url, timeout)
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

        logging.info(
            "%s | Status: %s | Response Time: %s ms | URL: %s",
            result["result"],
            result["status"],
            result.get("response_time_ms", "N/A"),
            redact_url(result["url"]),
        )

    return results, alerts, api_states, performance_states


def generate_and_save_report(results, slow_response_threshold_ms):
    summary = generate_report(results, slow_response_threshold_ms)

    logging.info("Monitoring Summary: %s", summary)

    report = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "results": results,
        "summary": summary,
    }

    try:
        save_json_atomic(report_path, report)
        logging.info("Report saved successfully: %s", report_path)

    except OSError as error:
        logging.exception("Failed to save API report: %s", error)
        return False

    return True


def main():
    logging.info("Starting API Monitoring...")

    config_data = load_monitoring_config()

    if config_data is None:
        return 1

    urls, timeout, slow_response_threshold_ms = config_data

    for url in urls:
        if not is_valid_url(url):
            logging.error("Invalid URL configured: %s", redact_url(url))
            return

    results, alerts, api_states, performance_states = run_monitoring_cycle(
        urls,
        timeout,
        slow_response_threshold_ms,
    )

    process_alerts(alerts, api_states, performance_states)

    report_saved = generate_and_save_report(
        results,
        slow_response_threshold_ms,
    )

    return 0 if report_saved else 1


if __name__ == "__main__":
    setup_logging()
    raise SystemExit(main())
