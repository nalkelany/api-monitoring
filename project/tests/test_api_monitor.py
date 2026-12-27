import json
import logging
import runpy
from io import StringIO
from unittest.mock import patch

import api_monitor
import api_observer.api_checker
import app_configuration.config_loader
import data_persistence.json_storage
import pytest
import runtime_state.state_manager
from api_monitor import (
    load_api_states,
    load_monitoring_config,
    load_performance_states,
    main,
    process_alerts,
    run_monitoring_cycle,
    validate_notification_config,
)
from security_utilities.url_security import hash_url
from system_observability import logging_setup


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


def test_main_config_os_error(monkeypatch):
    def mock_open(*args, **kwargs):
        raise PermissionError("Access denied")

    monkeypatch.setattr("builtins.open", mock_open)

    with patch("api_monitor.logger.error") as mock_log:
        main()

    mock_log.assert_called_once_with(
        "Failed to access config.json: %s",
        mock_log.call_args.args[1],
    )


def test_main_config_file_not_found(monkeypatch):
    def mock_open(*args, **kwargs):
        raise FileNotFoundError("File not found")

    monkeypatch.setattr("builtins.open", mock_open)

    with patch("api_monitor.logger.error") as mock_log:
        main()

    mock_log.assert_called_once_with("config.json not found.")


def test_main_invalid_json(monkeypatch):
    def mock_open(*args, **kwargs):

        return StringIO("{invalid json")

    monkeypatch.setattr("builtins.open", mock_open)

    with patch("api_monitor.logger.error") as mock_log:
        main()

    mock_log.assert_called_once_with("config.json contains invalid JSON.")


@pytest.mark.parametrize(
    "invalid_json",
    ["[]", "null", '"invalid"', "123"],
)
def test_main_invalid_config_structure(monkeypatch, invalid_json):

    monkeypatch.setattr(
        "builtins.open",
        lambda *args, **kwargs: StringIO(invalid_json),
    )

    with patch("api_monitor.logger.error") as mock_log:
        main()

    mock_log.assert_called_once_with("Configuration root must be a JSON object.")


def test_main_missing_urls_key(monkeypatch):

    monkeypatch.setattr(
        "builtins.open",
        lambda *args, **kwargs: StringIO('{"timeout": 5}'),
    )

    with patch("api_monitor.logger.error") as mock_log:
        main()

    mock_log.assert_called_once_with("'urls' key is missing from config.json.")


@pytest.mark.parametrize(
    "invalid_urls",
    ["https://example.com", None, 123, {}],
)
def test_main_urls_not_list(monkeypatch, invalid_urls):

    config = json.dumps({"urls": invalid_urls})

    monkeypatch.setattr(
        "builtins.open",
        lambda *args, **kwargs: StringIO(config),
    )

    with patch("api_monitor.logger.error") as mock_log:
        main()

    mock_log.assert_called_once_with("'urls' must be a list.")


def test_main_empty_urls(monkeypatch):

    monkeypatch.setattr(
        "builtins.open",
        lambda *args, **kwargs: StringIO('{"urls": []}'),
    )

    with patch("api_monitor.logger.error") as mock_log:
        main()

    mock_log.assert_called_once_with("No URLs configured in config.json.")


@pytest.mark.parametrize(
    "invalid_url",
    [123, None, {}, ["https://example.com"]],
)
def test_main_invalid_url_type(monkeypatch, invalid_url):

    config = json.dumps({"urls": [invalid_url]})

    monkeypatch.setattr(
        "builtins.open",
        lambda *args, **kwargs: StringIO(config),
    )

    with patch("api_monitor.logger.error") as mock_log:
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

    config = json.dumps({"urls": [invalid_url]})

    monkeypatch.setattr(
        "builtins.open",
        lambda *args, **kwargs: StringIO(config),
    )

    with patch("api_monitor.logger.error") as mock_log:
        main()

    mock_log.assert_called_once_with(
        "Invalid URL configured: %s",
        invalid_url,
    )


def test_main_uses_default_config_values(monkeypatch):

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

    mock_check.assert_called_once_with(
        "https://example.com",
        {
            "allow_private_networks": False,
            "allow_loopback": False,
            "allow_link_local": False,
            "allow_redirects": False,
            "allowed_private_networks": [],
        },
        2,
    )


def test_main_uses_custom_timeout(monkeypatch):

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

    mock_check.assert_called_once_with(
        "https://example.com",
        {
            "allow_private_networks": False,
            "allow_loopback": False,
            "allow_link_local": False,
            "allow_redirects": False,
            "allowed_private_networks": [],
        },
        10,
    )


def test_main_uses_custom_config_values(monkeypatch):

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

    mock_check.assert_called_once_with(
        "https://example.com",
        {
            "allow_private_networks": False,
            "allow_loopback": False,
            "allow_link_local": False,
            "allow_redirects": False,
            "allowed_private_networks": [],
        },
        5,
    )
    mock_report.assert_called_once()
    assert mock_report.call_args.args[1] == 2000


def test_main_invalid_config_values(monkeypatch):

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
        patch("api_monitor.logger.error") as mock_log,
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

    config = json.dumps({"urls": ["ftp://example.com"]})

    monkeypatch.setattr(
        "builtins.open",
        lambda *args, **kwargs: StringIO(config),
    )

    with (
        patch("api_monitor.logger.error") as mock_log,
        patch("api_monitor.check_api") as mock_check,
    ):
        main()

    mock_log.assert_called_once_with(
        "Invalid URL configured: %s",
        "ftp://example.com",
    )
    mock_check.assert_not_called()


def test_main_successful_monitoring(monkeypatch):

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
        patch("api_monitor.logger.exception") as mock_log,
    ):
        result = main()

    assert result == 1

    mock_log.assert_called_once()
    assert "Failed to save API report" in mock_log.call_args.args[0]


def test_process_alerts_unexpected_exception():
    alerts = [{"alert_type": "API DOWN"}]
    api_states = {"https://example.com": "Timeout"}
    performance_states = {}

    with (
        patch(
            "api_monitor.create_and_send_batch_alert",
            side_effect=RuntimeError("Unexpected error"),
        ),
        patch("api_monitor.save_api_states") as mock_api_save,
        patch("api_monitor.save_performance_states") as mock_perf_save,
        patch("api_monitor.logger.exception") as mock_log,
    ):
        process_alerts(alerts, api_states, performance_states)

    mock_log.assert_called_once()
    mock_api_save.assert_not_called()
    mock_perf_save.assert_not_called()


def test_main_module_execution(monkeypatch):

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
        lambda url, security_config, timeout: {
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

    with pytest.raises(SystemExit) as exc_info:
        runpy.run_path(api_monitor.__file__, run_name="__main__")

    assert exc_info.value.code == 0
    assert calls["logging"] == 1
    assert calls["report"] == 1


def test_main_returns_nonzero_when_config_load_fails(monkeypatch):
    monkeypatch.setattr(
        "api_monitor.load_monitoring_config",
        lambda: None,
    )

    assert main() == 1


def test_run_monitoring_cycle_redacts_sensitive_url_in_logs(monkeypatch, caplog):

    sensitive_url = "https://example.com/api?token=secret123"

    monkeypatch.setattr(
        "api_monitor.load_api_states",
        dict,
    )
    monkeypatch.setattr(
        "api_monitor.load_performance_states",
        dict,
    )
    monkeypatch.setattr(
        "api_monitor.check_api",
        lambda url, security_config, timeout: {
            "url": url,
            "result": "success",
            "status": "Healthy",
            "response_time_ms": 100,
        },
    )
    monkeypatch.setattr(
        "api_monitor.process_state_transition",
        lambda *args: [],
    )

    with caplog.at_level(logging.INFO):
        run_monitoring_cycle(
            [sensitive_url],
            10,
            1000,
            {
                "allow_private_networks": False,
                "allow_loopback": False,
                "allow_link_local": False,
                "allow_redirects": False,
                "allowed_private_networks": [],
            },
        )

    assert "secret123" not in caplog.text
    assert "%2A%2A%2A" in caplog.text


@pytest.mark.parametrize(
    ("config", "expected"),
    [
        ({"notifications": {"enabled": True}}, True),
        ({"notifications": {"enabled": False}}, False),
        ({}, True),
        ({"notifications": {}}, True),
    ],
)
def test_validate_notification_config_valid_values(config, expected):
    assert validate_notification_config(config) is expected


@pytest.mark.parametrize(
    "config",
    [
        {"notifications": None},
        {"notifications": []},
        {"notifications": "enabled"},
        {"notifications": {"enabled": "true"}},
        {"notifications": {"enabled": 1}},
        {"notifications": {"enabled": None}},
    ],
)
def test_validate_notification_config_invalid_values(config):
    with pytest.raises(TypeError):
        validate_notification_config(config)


def test_load_monitoring_config_uses_environment_config_path(tmp_path, monkeypatch):
    config_file = tmp_path / "custom_config.json"
    config_file.write_text(
        json.dumps(
            {
                "urls": ["https://example.com"],
                "timeout": 10,
                "slow_response_threshold_ms": 2000,
                "notifications": {"enabled": False},
            }
        ),
        encoding="utf-8",
    )

    monkeypatch.setenv("API_MONITOR_CONFIG", str(config_file))

    config = load_monitoring_config()

    assert config is not None
    assert config[0] == ["https://example.com"]
    assert config[4] is False
