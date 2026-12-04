import builtins
import importlib
import json
import pathlib
import pytest
import sqlite3

from data_persistence import database_updater


def test_import_database_updater_has_no_side_effects(monkeypatch):

    def unexpected_call(*args, **kwargs):
        raise AssertionError("Unexpected operation during import")

    monkeypatch.setattr(pathlib.Path, "mkdir", unexpected_call)
    monkeypatch.setattr(builtins, "open", unexpected_call)
    monkeypatch.setattr(sqlite3, "connect", unexpected_call)

    importlib.reload(database_updater)


def test_database_updater_does_not_duplicate_records(monkeypatch, tmp_path):

    data_dir = tmp_path / "data"
    report_path = data_dir / "api_report.json"
    db_path = data_dir / "api_monitoring.db"

    data_dir.mkdir()

    report = {
        "timestamp": "2026-12-04T10:00:00+00:00",
        "summary": {},
        "results": [
            {
                "url": "https://example.com",
                "status": 200,
                "result": "Healthy",
                "response_time_ms": 100,
            }
        ],
    }

    report_path.write_text(json.dumps(report))

    monkeypatch.setattr(database_updater, "DATA_DIR", data_dir)
    monkeypatch.setattr(database_updater, "report_path", report_path)
    monkeypatch.setattr(database_updater, "db_path", db_path)

    database_updater.main()

    with sqlite3.connect(db_path) as connection:
        count = connection.execute("SELECT COUNT(*) FROM api_results").fetchone()[0]

    assert count == 1


def test_database_updater_rolls_back_on_insert_failure(monkeypatch, tmp_path):

    data_dir = tmp_path / "data"
    data_dir.mkdir()

    report_path = data_dir / "api_report.json"
    db_path = data_dir / "api_monitoring.db"

    with sqlite3.connect(db_path) as connection:
        connection.execute("""
            CREATE TABLE api_results (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                url TEXT NOT NULL,
                status INTEGER,
                result TEXT NOT NULL,
                timestamp TEXT NOT NULL,
                response_time_ms REAL,
                UNIQUE(url, timestamp),
                CHECK(url != 'https://example.com/fail')
            )
        """)

    report = {
        "timestamp": "2026-12-04T10:00:00+00:00",
        "summary": {},
        "results": [
            {
                "url": "https://example.com/ok",
                "status": 200,
                "result": "Healthy",
                "response_time_ms": 100,
            },
            {
                "url": "https://example.com/fail",
                "status": 500,
                "result": "HTTP Error",
                "response_time_ms": 200,
            },
        ],
    }

    report_path.write_text(json.dumps(report))

    monkeypatch.setattr(database_updater, "DATA_DIR", data_dir)
    monkeypatch.setattr(database_updater, "report_path", report_path)
    monkeypatch.setattr(database_updater, "db_path", db_path)

    with pytest.raises(sqlite3.IntegrityError):
        database_updater.main()

    with sqlite3.connect(db_path) as connection:
        count = connection.execute("SELECT COUNT(*) FROM api_results").fetchone()[0]

    assert count == 0
