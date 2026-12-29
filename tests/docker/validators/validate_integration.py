import json
import sqlite3
import sys
from pathlib import Path

DB_PATH = Path("/app/local_data/databases/api_monitoring.db")

REPORT_PATH = Path("/app/local_data/reports/api_report.json")


def validate_report():
    if not REPORT_PATH.is_file():
        raise AssertionError(f"Report not found: {REPORT_PATH}")

    with REPORT_PATH.open(encoding="utf-8") as report_file:
        report = json.load(report_file)

    results = report["results"]
    summary = report["summary"]

    assert len(results) == 3

    expected_results = {
        "/healthy": ("Healthy", 200),
        "/not-found": ("HTTP Error", 404),
        "/delay": ("Timeout", None),
    }

    for result in results:
        path = result["url"].split(":8000")[-1]
        expected_status, expected_code = expected_results[path]

        assert result["result"] == expected_status
        assert result["status"] == expected_code

    assert summary["total"] == 3
    assert summary["healthy"] == 1
    assert summary["failed"] == 2
    assert summary["slow_apis"] == 1

    slow_apis = summary["slow_apis_details"]
    assert len(slow_apis) == 1
    assert slow_apis[0]["result"] == "Timeout"

    validate_database(report)

    validate_runtime_states()

    print("All integration validations passed.")


STATES_DIR = Path("/app/local_data/runtime")


def validate_runtime_states():
    api_states_path = STATES_DIR / "api_states.json"
    performance_states_path = STATES_DIR / "api_performance_states.json"

    with api_states_path.open(encoding="utf-8") as file:
        api_states = json.load(file)

    with performance_states_path.open(encoding="utf-8") as file:
        performance_states = json.load(file)

    assert len(api_states) == 3
    assert set(api_states.values()) == {
        "Healthy",
        "HTTP Error",
        "Timeout",
    }

    assert len(performance_states) == 1
    assert set(performance_states.values()) == {"Normal"}

    print("Runtime states validation passed.")


def validate_database(report):
    if not DB_PATH.is_file():
        raise AssertionError("Database file not found.")

    with sqlite3.connect(DB_PATH) as connection:
        cursor = connection.execute(
            """
            SELECT url, status, result
            FROM api_results
            WHERE timestamp = ?
            """,
            (report["timestamp"],),
        )

        records = cursor.fetchall()

    assert len(records) == 3, f"Expected 3 database records, found {len(records)}"

    actual_results = {url: (status, result) for url, status, result in records}

    expected_results = {
        "http://mock-api:8000/healthy": (200, "Healthy"),
        "http://mock-api:8000/not-found": (404, "HTTP Error"),
        "http://mock-api:8000/delay": (None, "Timeout"),
    }

    assert actual_results == expected_results

    print("Database validation passed.")


if __name__ == "__main__":
    try:
        validate_report()
    except (
        AssertionError,
        KeyError,
        ValueError,
        OSError,
        sqlite3.Error,
    ) as error:
        print(
            f"Integration validation failed: {error}",
            file=sys.stderr,
        )
        sys.exit(1)
