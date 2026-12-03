import requests
import pytest
import json
from unittest.mock import Mock, patch
from api_monitor import generate_report
from api_monitor import check_api
from api_monitor import is_valid_url
from api_monitor import validate_config
from api_monitor import save_json_atomic
from api_monitor import load_api_states, load_performance_states
from api_monitor import main
from api_monitor import save_performance_states, save_api_states
from api_monitor import redact_url
from api_monitor import hash_url
import api_observer.api_checker

def test_generate_report():
    results = [
        {
            "url": "https://example.com",
            "status": 200,
            "result": "Healthy",
            "response_time_ms": 100,
        },
        {
            "url": "https://example.com/error",
            "status": 404,
            "result": "HTTP Error",
            "response_time_ms": 200,
        },
        {
            "url": "https://example.com/slow",
            "status": None,
            "result": "Timeout",
            "response_time_ms": 300,
        },
        {
            "url": "https://example.com/slow-api",
            "status": 200,
            "result": "Healthy",
            "response_time_ms": 1500,
        },
    ]

    summary = generate_report(results)

    assert summary == {
        "total": 4,
        "healthy": 2,
        "failed": 2,
        "average_response_time_ms": 525.0,
        "min_response_time_ms": 100,
        "max_response_time_ms": 1500,
        "slow_apis": 1,
        "slow_apis_details": [
            {
                "url": "https://example.com/slow-api",
                "status": 200,
                "result": "Healthy",
                "response_time_ms": 1500,
            }
        ],
    }
    assert len(summary["slow_apis_details"]) == 1

    assert summary["slow_apis_details"][0]["url"] == ("https://example.com/slow-api")

    assert summary["slow_apis_details"][0]["response_time_ms"] == 1500


def test_check_api_healthy():
    mock_response = Mock()
    mock_response.status_code = 200

    with patch("api_monitor.requests.get", return_value=mock_response):
        result = check_api("https://example.com")

    assert result["url"] == "https://example.com"
    assert result["status"] == 200
    assert result["result"] == "Healthy"
    assert isinstance(result["response_time_ms"], (int, float))
    assert result["response_time_ms"] >= 0


def test_check_api_http_error():
    mock_response = Mock()
    mock_response.status_code = 404
    mock_response.raise_for_status.side_effect = requests.exceptions.HTTPError()

    with patch("api_monitor.requests.get", return_value=mock_response):
        result = check_api("https://example.com/missing")

    assert result["url"] == "https://example.com/missing"
    assert result["status"] == 404
    assert result["result"] == "HTTP Error"
    assert isinstance(result["response_time_ms"], (int, float))
    assert result["response_time_ms"] >= 0


def test_check_api_timeout():
    with patch(
        "api_monitor.requests.get",
        side_effect=requests.exceptions.Timeout,
    ):
        result = check_api("https://example.com/slow")

    assert result["url"] == "https://example.com/slow"
    assert result["status"] is None
    assert result["result"] == "Timeout"
    assert isinstance(result["response_time_ms"], (int, float))
    assert result["response_time_ms"] >= 0


def test_check_api_connection_error():
    with patch(
        "api_monitor.requests.get",
        side_effect=requests.exceptions.ConnectionError,
    ):
        result = check_api("https://example.com/unreachable")

    assert result["url"] == "https://example.com/unreachable"
    assert result["status"] is None
    assert result["result"] == "Connection Failed"
    assert isinstance(result["response_time_ms"], (int, float))
    assert result["response_time_ms"] >= 0


def test_check_api_request_failed():
    with patch(
        "api_monitor.requests.get",
        side_effect=requests.exceptions.RequestException,
    ):
        result = check_api("https://example.com/request-error")

    assert result["url"] == "https://example.com/request-error"
    assert result["status"] is None
    assert result["result"] == "Request Failed"
    assert isinstance(result["response_time_ms"], (int, float))
    assert result["response_time_ms"] >= 0


@pytest.mark.parametrize(
    "url, expected",
    [
        ("https://example.com", True),
        ("http://example.com/path", True),
        ("ftp://example.com", False),
        ("https://", False),
        ("https:// example.com", False),
        ("", False),
        (None, False),
        (123, False),
    ],
)
def test_is_valid_url(url, expected):
    assert is_valid_url(url) is expected


@pytest.mark.parametrize(
    "config",
    [
        {"timeout": 0},
        {"timeout": -1},
        {"timeout": "2"},
        {"timeout": True},
        {"timeout": float("nan")},
        {"timeout": float("inf")},
        {"timeout": float("-inf")},
        {"timeout": 10**10000},
        {"slow_response_threshold_ms": 10**10000},
        {"slow_response_threshold_ms": float("nan")},
        {"slow_response_threshold_ms": float("inf")},
        {"slow_response_threshold_ms": float("-inf")},
        {"slow_response_threshold_ms": 0},
        {"slow_response_threshold_ms": -100},
        {"slow_response_threshold_ms": "1000"},
        {"slow_response_threshold_ms": False},
    ],
)
def test_validate_config_invalid_values(config):
    with pytest.raises(ValueError):
        validate_config(config)


def test_validate_config_valid_values():
    config = {
        "timeout": 5,
        "slow_response_threshold_ms": 2000,
    }

    timeout, threshold = validate_config(config)

    assert timeout == 5
    assert threshold == 2000


def test_save_json_atomic_success(tmp_path):
    file_path = tmp_path / "test.json"
    data = {"status": "Healthy"}

    save_json_atomic(file_path, data)

    with open(file_path, "r", encoding="utf-8") as file:
        saved_data = json.load(file)

    assert saved_data == data
    assert not file_path.with_suffix(".tmp").exists()


def test_save_json_atomic_preserves_original_on_failure(tmp_path, monkeypatch):
    file_path = tmp_path / "test.json"
    original_data = {"status": "Healthy"}

    file_path.write_text(json.dumps(original_data), encoding="utf-8")

    def mock_replace(source, destination):
        raise OSError("Simulated write failure")

    monkeypatch.setattr("api_monitor.os.replace", mock_replace)

    with pytest.raises(OSError, match="Simulated write failure"):
        save_json_atomic(file_path, {"status": "Failed"})

    saved_data = json.loads(file_path.read_text(encoding="utf-8"))

    assert saved_data == original_data


def test_load_api_states_invalid_json(tmp_path, monkeypatch):
    states_file = tmp_path / "api_states.json"
    states_file.write_text("{invalid json", encoding="utf-8")

    monkeypatch.setattr("api_monitor.states_path", states_file)

    assert load_api_states() == {}


@pytest.mark.parametrize(
    "invalid_data",
    [
        [],
        {"url": 123},
        {"url": None},
    ],
)
def test_load_api_states_invalid_structure(tmp_path, monkeypatch, invalid_data):
    states_file = tmp_path / "api_states.json"
    states_file.write_text(json.dumps(invalid_data), encoding="utf-8")

    monkeypatch.setattr("api_monitor.states_path", states_file)

    assert load_api_states() == {}


def test_load_performance_states_invalid_json(tmp_path, monkeypatch):
    states_file = tmp_path / "api_performance_states.json"
    states_file.write_text("{invalid json", encoding="utf-8")

    monkeypatch.setattr("api_monitor.performance_states_path", states_file)

    assert load_performance_states() == {}


@pytest.mark.parametrize(
    "invalid_data",
    [
        [],
        {"url": "Unknown"},
        {"url": 123},
        {"url": ["Slow"]},
    ],
)
def test_load_performance_states_invalid_structure(tmp_path, monkeypatch, invalid_data):
    states_file = tmp_path / "api_performance_states.json"
    states_file.write_text(json.dumps(invalid_data), encoding="utf-8")

    monkeypatch.setattr("api_monitor.performance_states_path", states_file)

    assert load_performance_states() == {}


@pytest.mark.parametrize(
    "loader",
    [
        load_api_states,
        load_performance_states,
    ],
)
def test_load_states_os_error(monkeypatch, loader):
    def mock_open(*args, **kwargs):
        raise PermissionError("Access denied")

    monkeypatch.setattr("builtins.open", mock_open)

    assert loader() == {}


@pytest.mark.parametrize(
    "config",
    [None, [], "invalid", 123],
)
def test_validate_config_invalid_config_type(config):
    with pytest.raises(ValueError, match="config must be a dictionary"):
        validate_config(config)


@pytest.mark.parametrize(
    "config",
    [
        {},
        {"timeout": 5},
        {"slow_response_threshold_ms": 1000},
    ],
)
def test_validate_config_missing_keys(config):
    timeout, threshold = validate_config(config)

    assert timeout == 2 if "timeout" not in config else timeout == 5
    assert (
        threshold == 1000
        if "slow_response_threshold_ms" in config
        else threshold == 1000
    )


def test_main_config_os_error(monkeypatch):
    def mock_open(*args, **kwargs):
        raise PermissionError("Access denied")

    monkeypatch.setattr("builtins.open", mock_open)

    with patch("api_monitor.logging.error") as mock_log:
        main()

    mock_log.assert_called_once_with(
        "Failed to access config.json: %s",
        mock_log.call_args.args[1],
    )


def test_main_config_file_not_found(monkeypatch):
    def mock_open(*args, **kwargs):
        raise FileNotFoundError("File not found")

    monkeypatch.setattr("builtins.open", mock_open)

    with patch("api_monitor.logging.error") as mock_log:
        main()

    mock_log.assert_called_once_with("config.json not found.")


def test_main_invalid_json(monkeypatch):
    def mock_open(*args, **kwargs):
        from io import StringIO

        return StringIO("{invalid json")

    monkeypatch.setattr("builtins.open", mock_open)

    with patch("api_monitor.logging.error") as mock_log:
        main()

    mock_log.assert_called_once_with("config.json contains invalid JSON.")


@pytest.mark.parametrize(
    "invalid_json",
    ["[]", "null", '"invalid"', "123"],
)
def test_main_invalid_config_structure(monkeypatch, invalid_json):
    from io import StringIO

    monkeypatch.setattr(
        "builtins.open",
        lambda *args, **kwargs: StringIO(invalid_json),
    )

    with patch("api_monitor.logging.error") as mock_log:
        main()

    mock_log.assert_called_once_with("Configuration root must be a JSON object.")


def test_main_missing_urls_key(monkeypatch):
    from io import StringIO

    monkeypatch.setattr(
        "builtins.open",
        lambda *args, **kwargs: StringIO('{"timeout": 5}'),
    )

    with patch("api_monitor.logging.error") as mock_log:
        main()

    mock_log.assert_called_once_with("'urls' key is missing from config.json.")


@pytest.mark.parametrize(
    "invalid_urls",
    ["https://example.com", None, 123, {}],
)
def test_main_urls_not_list(monkeypatch, invalid_urls):
    from io import StringIO

    config = json.dumps({"urls": invalid_urls})

    monkeypatch.setattr(
        "builtins.open",
        lambda *args, **kwargs: StringIO(config),
    )

    with patch("api_monitor.logging.error") as mock_log:
        main()

    mock_log.assert_called_once_with("'urls' must be a list.")


def test_main_empty_urls(monkeypatch):
    from io import StringIO

    monkeypatch.setattr(
        "builtins.open",
        lambda *args, **kwargs: StringIO('{"urls": []}'),
    )

    with patch("api_monitor.logging.error") as mock_log:
        main()

    mock_log.assert_called_once_with("No URLs configured in config.json.")


@pytest.mark.parametrize(
    "invalid_url",
    [123, None, {}, ["https://example.com"]],
)
def test_main_invalid_url_type(monkeypatch, invalid_url):
    from io import StringIO

    config = json.dumps({"urls": [invalid_url]})

    monkeypatch.setattr(
        "builtins.open",
        lambda *args, **kwargs: StringIO(config),
    )

    with patch("api_monitor.logging.error") as mock_log:
        main()

    mock_log.assert_called_once_with("All URLs must be strings.")


@pytest.mark.parametrize(
    "invalid_url",
    [
        "ftp://example.com",
        "https://",
        "https:// example.com",
        "",
    ],
)
def test_main_invalid_url(monkeypatch, invalid_url):
    from io import StringIO

    config = json.dumps({"urls": [invalid_url]})

    monkeypatch.setattr(
        "builtins.open",
        lambda *args, **kwargs: StringIO(config),
    )

    with patch("api_monitor.logging.error") as mock_log:
        main()

    mock_log.assert_called_once_with(
        "Invalid URL configured: %s",
        invalid_url,
    )


def test_main_uses_default_config_values(monkeypatch):
    from io import StringIO

    config = json.dumps({"urls": ["https://example.com"]})

    monkeypatch.setattr(
        "builtins.open",
        lambda *args, **kwargs: StringIO(config),
    )

    with (
        patch("api_monitor.check_api") as mock_check,
        patch("api_monitor.process_alerts"),
        patch("api_monitor.generate_report", return_value={}),
        patch("runtime_state.state_manager.save_json_atomic"),
    ):
        mock_check.return_value = {
            "url": "https://example.com",
            "status": 200,
            "result": "Healthy",
            "response_time_ms": 100,
        }

        main()

    mock_check.assert_called_once_with("https://example.com", 2)


def test_main_uses_custom_timeout(monkeypatch):
    from io import StringIO

    config = json.dumps(
        {
            "urls": ["https://example.com"],
            "timeout": 10,
        }
    )

    monkeypatch.setattr(
        "builtins.open",
        lambda *args, **kwargs: StringIO(config),
    )

    with (
        patch("api_monitor.check_api") as mock_check,
        patch("api_monitor.process_alerts"),
        patch("api_monitor.generate_report", return_value={}),
        patch("runtime_state.state_manager.save_json_atomic"),
    ):
        mock_check.return_value = {
            "url": "https://example.com",
            "status": 200,
            "result": "Healthy",
            "response_time_ms": 100,
        }

        main()

    mock_check.assert_called_once_with("https://example.com", 10)


def test_main_uses_custom_config_values(monkeypatch):
    from io import StringIO

    config = json.dumps(
        {
            "urls": ["https://example.com"],
            "timeout": 5,
            "slow_response_threshold_ms": 2000,
        }
    )

    monkeypatch.setattr(
        "builtins.open",
        lambda *args, **kwargs: StringIO(config),
    )

    with (
        patch("api_monitor.check_api") as mock_check,
        patch("api_monitor.process_alerts"),
        patch("api_monitor.generate_report", return_value={}) as mock_report,
        patch("runtime_state.state_manager.save_json_atomic"),
    ):
        mock_check.return_value = {
            "url": "https://example.com",
            "status": 200,
            "result": "Healthy",
            "response_time_ms": 100,
        }

        main()

    mock_check.assert_called_once_with("https://example.com", 5)
    mock_report.assert_called_once()
    assert mock_report.call_args.args[1] == 2000


def test_main_invalid_config_values(monkeypatch):
    from io import StringIO

    config = json.dumps(
        {
            "urls": ["https://example.com"],
            "timeout": -1,
        }
    )

    monkeypatch.setattr(
        "builtins.open",
        lambda *args, **kwargs: StringIO(config),
    )

    with (
        patch("api_monitor.logging.error") as mock_log,
        patch("api_monitor.check_api") as mock_check,
    ):
        main()

    mock_log.assert_called_once()

    args = mock_log.call_args.args

    assert args[0] == "%s"
    assert isinstance(args[1], ValueError)
    assert str(args[1]) == ("Configuration error: timeout must be a positive number.")
    mock_check.assert_not_called()


def test_main_stops_on_invalid_url(monkeypatch):
    from io import StringIO

    config = json.dumps({"urls": ["ftp://example.com"]})

    monkeypatch.setattr(
        "builtins.open",
        lambda *args, **kwargs: StringIO(config),
    )

    with (
        patch("api_monitor.logging.error") as mock_log,
        patch("api_monitor.check_api") as mock_check,
    ):
        main()

    mock_log.assert_called_once_with(
        "Invalid URL configured: %s",
        "ftp://example.com",
    )
    mock_check.assert_not_called()


def test_main_successful_monitoring(monkeypatch):
    from io import StringIO

    config = json.dumps(
        {
            "urls": ["https://example.com"],
            "timeout": 5,
            "slow_response_threshold_ms": 1000,
        }
    )

    monkeypatch.setattr(
        "builtins.open",
        lambda *args, **kwargs: StringIO(config),
    )

    mock_result = {
        "url": "https://example.com",
        "status": 200,
        "result": "Healthy",
        "response_time_ms": 100,
    }

    with (
        patch("api_monitor.check_api", return_value=mock_result),
        patch("api_monitor.process_alerts") as mock_alerts,
        patch("api_monitor.generate_report", return_value={"total": 1}),
        patch("api_monitor.save_json_atomic") as mock_save,
    ):
        main()

    mock_alerts.assert_called_once()
    mock_save.assert_called_once()

    saved_data = mock_save.call_args.args[1]

    assert saved_data["results"] == [mock_result]
    assert saved_data["summary"] == {"total": 1}
    assert "timestamp" in saved_data


from api_monitor import process_alerts


def test_process_alerts_without_alerts():
    with (
        patch("api_monitor.save_api_states") as mock_api,
        patch("api_monitor.save_performance_states") as mock_performance,
    ):
        process_alerts([], {}, {})

    mock_api.assert_called_once_with({})
    mock_performance.assert_called_once_with({})


def test_process_alerts_with_successful_delivery():
    alerts = [{"type": "API DOWN"}]
    api_states = {"url": "DOWN"}
    performance_states = {"url": "Slow"}

    with (
        patch(
            "api_monitor.create_and_send_batch_alert",
            return_value={"telegram": "success", "email": "failed"},
        ),
        patch("api_monitor.save_api_states") as mock_api,
        patch("api_monitor.save_performance_states") as mock_performance,
    ):
        process_alerts(alerts, api_states, performance_states)

    mock_api.assert_called_once_with(api_states)
    mock_performance.assert_called_once_with(performance_states)


def test_process_alerts_with_failed_delivery():
    alerts = [{"type": "API DOWN"}]

    with (
        patch(
            "api_monitor.create_and_send_batch_alert",
            return_value={"telegram": "failed", "email": "failed"},
        ),
        patch("api_monitor.save_api_states") as mock_api,
        patch("api_monitor.save_performance_states") as mock_performance,
    ):
        process_alerts(alerts, {}, {})

    mock_api.assert_not_called()
    mock_performance.assert_not_called()


def test_main_api_down_alert(monkeypatch):
    from io import StringIO

    config = json.dumps(
        {
            "urls": ["https://example.com"],
        }
    )

    monkeypatch.setattr(
        "builtins.open",
        lambda *args, **kwargs: StringIO(config),
    )

    with (
        patch(
            "api_monitor.load_api_states",
            return_value={"https://example.com": "Healthy"},
        ),
        patch("api_monitor.load_performance_states", return_value={}),
        patch(
            "api_monitor.check_api",
            return_value={
                "url": "https://example.com",
                "status": None,
                "result": "Timeout",
                "response_time_ms": 200,
            },
        ),
        patch("api_monitor.process_alerts") as mock_alerts,
        patch("api_monitor.generate_report", return_value={}),
        patch("runtime_state.state_manager.save_json_atomic"),
    ):
        main()

    alerts = mock_alerts.call_args.args[0]

    assert len(alerts) == 1
    assert alerts[0]["alert_type"] == "API DOWN"
    assert alerts[0]["status"] == "Timeout"


def test_main_api_recovered_alert(monkeypatch):
    from io import StringIO

    config = json.dumps(
        {
            "urls": ["https://example.com"],
        }
    )

    monkeypatch.setattr(
        "builtins.open",
        lambda *args, **kwargs: StringIO(config),
    )

    with (
        patch(
            "api_monitor.load_api_states",
            return_value={hash_url("https://example.com"): "Timeout"},
        ),
        patch("api_monitor.load_performance_states", return_value={}),
        patch(
            "api_monitor.check_api",
            return_value={
                "url": "https://example.com",
                "status": 200,
                "result": "Healthy",
                "response_time_ms": 100,
            },
        ),
        patch("api_monitor.process_alerts") as mock_alerts,
        patch("api_monitor.generate_report", return_value={}),
        patch("runtime_state.state_manager.save_json_atomic"),
    ):
        main()

    alerts = mock_alerts.call_args.args[0]

    assert len(alerts) == 1
    assert alerts[0]["alert_type"] == "API RECOVERED"
    assert alerts[0]["status"] == "Healthy"


def test_main_api_still_down_no_new_alert(monkeypatch):
    from io import StringIO

    config = json.dumps(
        {
            "urls": ["https://example.com"],
        }
    )

    monkeypatch.setattr(
        "builtins.open",
        lambda *args, **kwargs: StringIO(config),
    )

    with (
        patch(
            "api_monitor.load_api_states",
            return_value={hash_url("https://example.com"): "Timeout"},
        ),
        patch("api_monitor.load_performance_states", return_value={}),
        patch(
            "api_monitor.check_api",
            return_value={
                "url": "https://example.com",
                "status": None,
                "result": "Timeout",
                "response_time_ms": 200,
            },
        ),
        patch("api_monitor.process_alerts") as mock_alerts,
        patch("api_monitor.generate_report", return_value={}),
        patch("runtime_state.state_manager.save_json_atomic"),
    ):
        main()

    alerts = mock_alerts.call_args.args[0]

    assert alerts == []


def test_main_slow_response_alert(monkeypatch):
    from io import StringIO

    config = json.dumps(
        {
            "urls": ["https://example.com"],
            "slow_response_threshold_ms": 1000,
        }
    )

    monkeypatch.setattr(
        "builtins.open",
        lambda *args, **kwargs: StringIO(config),
    )

    with (
        patch(
            "api_monitor.load_api_states",
            return_value={"https://example.com": "Healthy"},
        ),
        patch("api_monitor.load_performance_states", return_value={}),
        patch(
            "api_monitor.check_api",
            return_value={
                "url": "https://example.com",
                "status": 200,
                "result": "Healthy",
                "response_time_ms": 1500,
            },
        ),
        patch("api_monitor.process_alerts") as mock_alerts,
        patch("api_monitor.generate_report", return_value={}),
        patch("runtime_state.state_manager.save_json_atomic"),
    ):
        main()

    alerts = mock_alerts.call_args.args[0]

    assert len(alerts) == 1
    assert alerts[0]["alert_type"] == "SLOW RESPONSE"


def test_main_response_time_recovered_alert(monkeypatch):
    from io import StringIO

    config = json.dumps(
        {
            "urls": ["https://example.com"],
            "slow_response_threshold_ms": 1000,
        }
    )

    monkeypatch.setattr(
        "builtins.open",
        lambda *args, **kwargs: StringIO(config),
    )

    with (
        patch(
            "api_monitor.load_api_states",
            return_value={hash_url("https://example.com"): "Healthy"},
        ),
        patch(
            "api_monitor.load_performance_states",
            return_value={hash_url("https://example.com"): "Slow"},
        ),
        patch(
            "api_monitor.check_api",
            return_value={
                "url": "https://example.com",
                "status": 200,
                "result": "Healthy",
                "response_time_ms": 500,
            },
        ),
        patch("api_monitor.process_alerts") as mock_alerts,
        patch("api_monitor.generate_report", return_value={}),
        patch("runtime_state.state_manager.save_json_atomic"),
    ):
        main()

    alerts = mock_alerts.call_args.args[0]

    assert len(alerts) == 1
    assert alerts[0]["alert_type"] == "RESPONSE TIME RECOVERED"


def test_main_report_save_os_error(monkeypatch):
    from io import StringIO

    config = json.dumps(
        {
            "urls": ["https://example.com"],
        }
    )

    monkeypatch.setattr(
        "builtins.open",
        lambda *args, **kwargs: StringIO(config),
    )

    with (
        patch("api_monitor.load_api_states", return_value={}),
        patch("api_monitor.load_performance_states", return_value={}),
        patch(
            "api_monitor.check_api",
            return_value={
                "url": "https://example.com",
                "status": 200,
                "result": "Healthy",
                "response_time_ms": 100,
            },
        ),
        patch("api_monitor.process_alerts"),
        patch("api_monitor.generate_report", return_value={}),
        patch(
            "api_monitor.save_json_atomic",
            side_effect=OSError("Permission denied"),
        ),
        patch("api_monitor.logging.exception") as mock_log,
    ):
        main()

    mock_log.assert_called_once()
    assert "Failed to save API report" in mock_log.call_args.args[0]


def test_save_json_atomic_temp_cleanup_error(tmp_path, monkeypatch):
    from api_monitor import save_json_atomic
    from pathlib import Path

    report_path = tmp_path / "report.json"

    original_unlink = Path.unlink

    def mock_unlink(self, *args, **kwargs):
        if self.suffix == ".tmp":
            raise OSError("Permission denied")
        return original_unlink(self, *args, **kwargs)

    monkeypatch.setattr(Path, "unlink", mock_unlink)

    with patch("api_monitor.logging.warning") as mock_log:
        save_json_atomic(report_path, {"status": "Healthy"})

    assert report_path.exists()
    mock_log.assert_called_once()
    assert "Failed to remove temporary file" in mock_log.call_args.args[0]


def test_is_valid_url_value_error():
    with patch(
        "app_configuration.url_validator.urlparse",
        side_effect=ValueError("Invalid URL"),
    ):
        assert is_valid_url("https://example.com") is False


def test_load_api_states_file_not_found(tmp_path, monkeypatch):
    monkeypatch.setattr(
        "api_monitor.states_path",
        tmp_path / "nonexistent.json",
    )

    result = load_api_states()

    assert result == {}


def test_load_api_states_os_error(monkeypatch):
    monkeypatch.setattr(
        "runtime_state.state_manager.open",
        lambda *args, **kwargs: (_ for _ in ()).throw(OSError("Permission denied")),
        raising=False,
    )

    with patch("api_monitor.logging.error") as mock_log:
        result = load_api_states()

    assert result == {}
    mock_log.assert_called_once()
    assert "Could not read api_states.json" in mock_log.call_args.args[0]


@pytest.mark.parametrize(
    "states",
    [
        {123: "Healthy"},
        {"https://example.com": 123},
    ],
)
def test_load_api_states_invalid_entry(tmp_path, monkeypatch, states):
    states_file = tmp_path / "states.json"
    states_file.write_text("{}", encoding="utf-8")

    monkeypatch.setattr("api_monitor.states_path", states_file)

    with (
        patch("api_monitor.json.load", return_value=states),
        patch("api_monitor.logging.error") as mock_log,
    ):
        result = load_api_states()

    assert result == {}
    mock_log.assert_called_once()


@pytest.mark.parametrize(
    "states",
    [
        {123: "Normal"},
        {"https://example.com": 123},
        {"https://example.com": "Healthy"},
    ],
)
def test_load_performance_states_invalid_entry(tmp_path, monkeypatch, states):
    states_file = tmp_path / "performance_states.json"
    states_file.write_text("{}", encoding="utf-8")

    monkeypatch.setattr(
        "api_monitor.performance_states_path",
        states_file,
    )

    with (
        patch("api_monitor.json.load", return_value=states),
        patch("api_monitor.logging.error") as mock_log,
    ):
        result = load_performance_states()

    assert result == {}
    mock_log.assert_called_once()


def test_load_api_states_success(tmp_path, monkeypatch):
    states = {
        "https://example.com": "Healthy",
        "https://httpbin.org": "Timeout",
    }

    states_file = tmp_path / "states.json"
    states_file.write_text(json.dumps(states), encoding="utf-8")

    monkeypatch.setattr("api_monitor.states_path", states_file)

    result = load_api_states()

    expected_states = {hash_url(url): state for url, state in states.items()}

    assert result == expected_states


def test_load_performance_states_success(tmp_path, monkeypatch):
    states = {
        "https://example.com": "Normal",
        "https://httpbin.org": "Slow",
    }

    states_file = tmp_path / "performance_states.json"
    states_file.write_text(json.dumps(states), encoding="utf-8")

    monkeypatch.setattr(
        "api_monitor.performance_states_path",
        states_file,
    )

    result = load_performance_states()

    expected_states = {hash_url(url): state for url, state in states.items()}

    assert result == expected_states


def test_save_performance_states():
    import api_monitor

    states = {
        "https://example.com": "Slow",
    }

    with patch("runtime_state.state_manager.save_json_atomic") as mock_save:
        save_performance_states(states)

    mock_save.assert_called_once_with(
        api_monitor.performance_states_path,
        states,
    )


def test_save_api_states():
    import api_monitor

    states = {
        "https://example.com": "Healthy",
    }

    with patch("runtime_state.state_manager.save_json_atomic") as mock_save:
        save_api_states(states)

    mock_save.assert_called_once_with(
        api_monitor.states_path,
        states,
    )


def test_load_performance_states_file_not_found(tmp_path, monkeypatch):
    monkeypatch.setattr(
        "api_monitor.performance_states_path",
        tmp_path / "nonexistent.json",
    )

    result = load_performance_states()

    assert result == {}


def test_process_alerts_unexpected_exception():
    alerts = [{"alert_type": "API DOWN"}]
    api_states = {"https://example.com": "Timeout"}
    performance_states = {}

    with patch(
        "api_monitor.create_and_send_batch_alert",
        side_effect=RuntimeError("Unexpected error"),
    ):
        with patch("api_monitor.save_api_states") as mock_api_save:
            with patch("api_monitor.save_performance_states") as mock_perf_save:
                with patch("api_monitor.logging.exception") as mock_log:
                    process_alerts(alerts, api_states, performance_states)

    mock_log.assert_called_once()
    mock_api_save.assert_not_called()
    mock_perf_save.assert_not_called()


def test_redact_url():
    url = (
        "https://example.com/api?"
        "api_key=12345&token=abcdef&password=secret123&"
        "region=eu"
    )

    result = redact_url(url)

    assert "api_key=%2A%2A%2A" in result
    assert "token=%2A%2A%2A" in result
    assert "password=%2A%2A%2A" in result
    assert "region=eu" in result

    assert "12345" not in result
    assert "abcdef" not in result
    assert "secret123" not in result


def test_hash_url():
    url = "https://example.com/api?token=secret123"

    result = hash_url(url)

    assert isinstance(result, str)
    assert len(result) == 64
    assert result == hash_url(url)
    assert "secret123" not in result


def test_load_api_states_existing_hash(tmp_path, monkeypatch):
    url = "https://example.com"
    url_key = hash_url(url)

    states = {url_key: "Healthy"}

    states_file = tmp_path / "states.json"
    states_file.write_text(json.dumps(states), encoding="utf-8")

    monkeypatch.setattr("api_monitor.states_path", states_file)

    result = load_api_states()

    assert result == states


def test_load_performance_states_existing_hash(tmp_path, monkeypatch):
    url = "https://example.com"
    url_key = hash_url(url)

    states = {url_key: "Slow"}

    states_file = tmp_path / "performance_states.json"
    states_file.write_text(json.dumps(states), encoding="utf-8")

    monkeypatch.setattr(
        "api_monitor.performance_states_path",
        states_file,
    )

    result = load_performance_states()

    assert result == states


def test_load_api_states_invalid_key(tmp_path, monkeypatch):
    states = {"invalid-key": "Healthy"}

    states_file = tmp_path / "states.json"
    states_file.write_text(json.dumps(states), encoding="utf-8")

    monkeypatch.setattr("api_monitor.states_path", states_file)

    result = load_api_states()

    assert result == {}


def test_load_performance_states_invalid_key(tmp_path, monkeypatch):
    states = {"invalid-key": "Slow"}

    states_file = tmp_path / "performance_states.json"
    states_file.write_text(json.dumps(states), encoding="utf-8")

    monkeypatch.setattr(
        "api_monitor.performance_states_path",
        states_file,
    )

    result = load_performance_states()

    assert result == {}


def test_is_valid_url_invalid_port():
    assert is_valid_url("https://example.com:99999") is False


def test_is_valid_url_port_validation():
    assert is_valid_url("https://example.com:abc") is False
    assert is_valid_url("https://example.com:0") is False
    assert is_valid_url("https://example.com:8080") is True


def test_redact_url_credentials_and_fragment():
    url = (
        "https://admin:secret123@example.com/api"
        "?token=abc123#region?access_token=xyz789"
    )

    result = redact_url(url)

    assert "admin" not in result
    assert "secret123" not in result
    assert "abc123" not in result
    assert "xyz789" not in result
    assert "example.com" in result
    assert "token=%2A%2A%2A" in result
    assert result.endswith("#***")


def test_generate_report_invalid_response_times():
    results = [
        {"result": "Healthy", "response_time_ms": 100},
        {"result": "Healthy", "response_time_ms": None},
        {"result": "Healthy", "response_time_ms": "invalid"},
        {"result": "Healthy", "response_time_ms": True},
        {"result": "Healthy", "response_time_ms": float("nan")},
        {"result": "Healthy", "response_time_ms": float("inf")},
    ]

    report = generate_report(results)

    assert report["total"] == 6
    assert report["healthy"] == 6
    assert report["failed"] == 0
    assert report["average_response_time_ms"] == 100
    assert report["min_response_time_ms"] == 100
    assert report["max_response_time_ms"] == 100
    assert report["slow_apis"] == 0
    assert report["slow_apis_details"] == []


def test_generate_report_incomplete_results():
    results = [
        None,
        "invalid",
        {},
        {"response_time_ms": 200},
    ]

    report = generate_report(results)

    assert report["total"] == 4
    assert report["healthy"] == 0
    assert report["failed"] == 0
    assert report["average_response_time_ms"] == 200
    assert report["min_response_time_ms"] == 200
    assert report["max_response_time_ms"] == 200
    assert report["slow_apis"] == 0


def test_load_api_states_invalid_state(tmp_path, monkeypatch):
    states_file = tmp_path / "api_states.json"
    states_file.write_text(
        json.dumps({"https://example.com": "Unknown"}),
        encoding="utf-8",
    )

    monkeypatch.setattr("api_monitor.states_path", states_file)

    assert load_api_states() == {}


import runpy
import api_monitor


def test_main_module_execution(monkeypatch):
    import logging_setup
    import app_configuration.config_loader
    import runtime_state.state_manager
    import data_persistence.json_storage

    calls = {"logging": 0, "report": 0}

    monkeypatch.setattr(
        logging_setup,
        "setup_logging",
        lambda: calls.update(logging=calls["logging"] + 1),
    )

    monkeypatch.setattr(
        app_configuration.config_loader,
        "load_config",
        lambda path: {"urls": ["https://example.com"]},
    )

    monkeypatch.setattr(
        api_observer.api_checker,
        "check_api",
        lambda url, timeout: {
            "url": url,
            "status": 200,
            "result": "Healthy",
            "response_time_ms": 100,
        },
    )

    monkeypatch.setattr(
        runtime_state.state_manager,
        "load_api_states",
        lambda *args: {},
    )

    monkeypatch.setattr(
        runtime_state.state_manager,
        "load_performance_states",
        lambda *args: {},
    )

    monkeypatch.setattr(
        runtime_state.state_manager,
        "save_api_states",
        lambda *args: None,
    )

    monkeypatch.setattr(
        runtime_state.state_manager,
        "save_performance_states",
        lambda *args: None,
    )

    def mock_save_json(path, data):
        calls["report"] += 1

    monkeypatch.setattr(
        data_persistence.json_storage,
        "save_json_atomic",
        mock_save_json,
    )

    runpy.run_path(api_monitor.__file__, run_name="__main__")

    assert calls["logging"] == 1
    assert calls["report"] == 1
