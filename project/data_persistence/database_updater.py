import json
import math
import sqlite3
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parent.parent
BASE_DIR = PROJECT_DIR.parent
DATA_DIR = BASE_DIR / "local_data"

db_path = DATA_DIR / "databases" / "api_monitoring.db"
report_path = DATA_DIR / "reports" / "api_report.json"


def main():
    """Validate the monitoring report and update the SQLite database.

    Reads the JSON report, validates its structure and API results,
    creates the database table if needed, and inserts new records.

    Raises:
        TypeError: If the report or its fields have invalid types.
        ValueError: If the report contains invalid or missing data.
        sqlite3.Error: If a database operation fails.
        FileNotFoundError: If the report file does not exist.
        json.JSONDecodeError: If the report contains invalid JSON.
    """

    db_path.parent.mkdir(parents=True, exist_ok=True)

    with open(report_path, "r") as file:
        report = json.load(file)

    if not isinstance(report, dict):
        raise TypeError("Report must be a dictionary")

    if not isinstance(report.get("summary"), dict):
        raise TypeError("Invalid report summary")

    if not isinstance(report.get("results"), list):
        raise TypeError("Report results must be a list")

    if not report["results"]:
        raise ValueError("Report contains no API results")

    required_fields = {
        "url",
        "status",
        "result",
        "response_time_ms",
    }

    for item in report["results"]:
        if not isinstance(item, dict):
            raise TypeError("Each result must be a dictionary")

        missing_fields = required_fields - item.keys()

        if missing_fields:
            raise ValueError(f"Missing fields in API result: {missing_fields}")

    for item in report["results"]:
        if not isinstance(item["url"], str) or not item["url"].strip():
            raise ValueError("Invalid API URL")

        if not isinstance(item["result"], str) or not item["result"].strip():
            raise ValueError("Invalid API result")

        if item["status"] is not None and (
            isinstance(item["status"], bool)
            or not isinstance(item["status"], int)
            or not 100 <= item["status"] <= 599
        ):
            raise ValueError("Invalid HTTP status")

        if (
            isinstance(item["response_time_ms"], bool)
            or not isinstance(item["response_time_ms"], (int, float))
            or not math.isfinite(item["response_time_ms"])
        ):
            raise ValueError("Invalid response time")

        if item["response_time_ms"] < 0:
            raise ValueError("Response time cannot be negative")

    timestamp = report["timestamp"]
    connection = None

    try:
        connection = sqlite3.connect(db_path)

        with connection:
            cursor = connection.cursor()

            cursor.execute("""
                CREATE TABLE IF NOT EXISTS api_results (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    url TEXT NOT NULL,
                    status INTEGER,
                    result TEXT NOT NULL,
                    timestamp TEXT NOT NULL,
                    response_time_ms REAL,
                    UNIQUE (url, timestamp)
                )
            """)

            cursor.execute("""
                CREATE UNIQUE INDEX IF NOT EXISTS
                idx_api_results_url_timestamp
                ON api_results (url, timestamp)
            """)

            cursor.executemany(
                """
                INSERT INTO api_results (
                    url,
                    status,
                    result,
                    timestamp,
                    response_time_ms
                )
                VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(url, timestamp) DO NOTHING
                """,
                [
                    (
                        item["url"],
                        item["status"],
                        item["result"],
                        timestamp,
                        item["response_time_ms"],
                    )
                    for item in report["results"]
                ],
            )

            cursor.execute(
                """
                SELECT result, COUNT(*)
                FROM api_results
                WHERE result != ?
                GROUP BY result
                ORDER BY COUNT(*) DESC
                """,
                ("Healthy",),
            )

            for row in cursor.fetchall():
                print(row)

            cursor.execute("SELECT COUNT(*) FROM api_results")
            print("Total records:", cursor.fetchone()[0])

    except sqlite3.Error as error:
        print(f"Database error: {error}")
        raise

    finally:
        if connection is not None:
            connection.close()

    print("Database updated successfully.")


if __name__ == "__main__":
    main()
