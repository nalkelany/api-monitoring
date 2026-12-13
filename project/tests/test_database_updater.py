import builtins
import importlib
import json
import pathlib
import sqlite3
from contextlib import closing
from pathlib import Path

import pytest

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

    with closing(sqlite3.connect(db_path)) as connection, connection:
        count = connection.execute(
            "SELECT COUNT(*) FROM api_results"
        ).fetchone()[0]

    assert count == 1


def test_database_updater_rolls_back_on_insert_failure(monkeypatch, tmp_path):

    data_dir = tmp_path / "data"
    data_dir.mkdir()

    report_path = data_dir / "api_report.json"
    db_path = data_dir / "api_monitoring.db"

    with closing(sqlite3.connect(db_path)) as connection, connection:
        connection.execute("""
                CREATE TABLE api_results(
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

    with closing(sqlite3.connect(db_path)) as connection, connection:
        count = connection.execute(
            "SELECT COUNT(*) FROM api_results"
        ).fetchone()[0]

    assert count == 0


@pytest.mark.parametrize(
    ("report", "expected_error"),
    [
        ([], TypeError),
        ({"summary": None, "results": []}, TypeError),
        ({"summary": {}, "results": None}, TypeError),
        ({"summary": {}, "results": []}, ValueError),
        ({"summary": {}, "results": [None]}, TypeError),
        (
            {
                "summary": {},
                "results": [{"url": "https://example.com"}],
            },
            ValueError,
        ),
        (
            {
                "summary": {},
                "results": [
                    {
                        "url": "",
                        "status": 200,
                        "result": "Healthy",
                        "response_time_ms": 100,
                    }
                ],
            },
            ValueError,
        ),
        (
            {
                "summary": {},
                "results": [
                    {
                        "url": "https://example.com",
                        "status": 200,
                        "result": "",
                        "response_time_ms": 100,
                    }
                ],
            },
            ValueError,
        ),
        *[
            (
                {
                    "summary": {},
                    "results": [
                        {
                            "url": "https://example.com",
                            "status": status,
                            "result": "Healthy",
                            "response_time_ms": 100,
                        }
                    ],
                },
                ValueError,
            )
            for status in [True, "200", 99, 600]
        ],
        *[
            (
                {
                    "summary": {},
                    "results": [
                        {
                            "url": "https://example.com",
                            "status": 200,
                            "result": "Healthy",
                            "response_time_ms": value,
                        }
                    ],
                },
                ValueError,
            )
            for value in [True, "100", float("inf"), float("nan"), -1]
        ],
    ],
)
def test_database_updater_rejects_invalid_reports(
    monkeypatch, tmp_path, report, expected_error
):
    data_dir = tmp_path / "data"
    data_dir.mkdir()

    report_path = data_dir / "api_report.json"
    report_path.write_text(json.dumps(report))

    monkeypatch.setattr(database_updater, "DATA_DIR", data_dir)
    monkeypatch.setattr(database_updater, "report_path", report_path)
    monkeypatch.setattr(database_updater, "db_path", data_dir / "api_monitoring.db")

    with pytest.raises(expected_error):
        database_updater.main()


def test_database_updater_prints_statistics(capsys, monkeypatch, tmp_path):
    data_dir = tmp_path / "data"
    data_dir.mkdir()

    report_path = data_dir / "api_report.json"
    report_path.write_text(
        json.dumps(
            {
                "timestamp": "2026-12-13T00:00:00",
                "summary": {},
                "results": [
                    {
                        "url": "https://example.com",
                        "status": 200,
                        "result": "Healthy",
                        "response_time_ms": 100,
                    },
                    {
                        "url": "https://example.org",
                        "status": 503,
                        "result": "Unhealthy",
                        "response_time_ms": 500,
                    },
                ],
            }
        )
    )

    monkeypatch.setattr(database_updater, "DATA_DIR", data_dir)
    monkeypatch.setattr(database_updater, "report_path", report_path)
    monkeypatch.setattr(database_updater, "db_path", data_dir / "test.db")

    database_updater.main()

    output = capsys.readouterr().out

    assert "Total records:" in output
    assert "Database updated successfully." in output


def test_database_updater_runs_as_script(tmp_path):
    import subprocess
    import sys

    project_root = Path(__file__).resolve().parents[1]
    script_path = project_root / "data_persistence" / "database_updater.py"

    data_dir = tmp_path / "local_data"
    reports_dir = data_dir / "reports"
    databases_dir = data_dir / "databases"

    reports_dir.mkdir(parents=True)
    databases_dir.mkdir()

    report = {
        "timestamp": "2026-12-13T00:00:00",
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

    (reports_dir / "api_report.json").write_text(
        json.dumps(report),
        encoding="utf-8",
    )

    isolated_script = tmp_path / "database_updater.py"
    source = script_path.read_text(encoding="utf-8")

    source = source.replace(
        "BASE_DIR = Path(__file__).resolve().parent.parent",
        f'BASE_DIR = Path(r"{tmp_path}")',
    )

    isolated_script.write_text(source, encoding="utf-8")

    result = subprocess.run(
        [sys.executable, str(isolated_script)],
        capture_output=True,
        text=True,
        cwd=project_root,
        check=False,
    )

    assert result.returncode == 0, result.stderr
    assert "Database updated successfully." in result.stdout
