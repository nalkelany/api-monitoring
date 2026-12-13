import json
from unittest.mock import patch

import pytest

from runtime_state.state_manager import (
    load_api_states,
    load_performance_states,
    save_api_states,
    save_performance_states,
)
from security_utilities.url_security import hash_url

VALID_API_STATES = {
    "Healthy",
    "Timeout",
    "HTTP Error",
    "Connection Failed",
    "Request Failed",
}


def test_load_api_states_normalizes_uppercase_hash(tmp_path):
    states_file = tmp_path / "api_states.json"
    uppercase_hash = "A" * 64

    states_file.write_text(
        json.dumps({uppercase_hash: "Healthy"}),
        encoding="utf-8",
    )

    result = load_api_states(states_file, {"Healthy", "Timeout"})

    assert result == {"a" * 64: "Healthy"}


def test_load_api_states_invalid_json(tmp_path):
    states_file = tmp_path / "api_states.json"
    states_file.write_text("{invalid json", encoding="utf-8")

    assert load_api_states(states_file, VALID_API_STATES) == {}


@pytest.mark.parametrize(
    "invalid_data",
    [
        [],
        {"url": 123},
        {"url": None},
    ],
)
def test_load_api_states_invalid_structure(tmp_path, invalid_data):
    states_file = tmp_path / "api_states.json"
    states_file.write_text(json.dumps(invalid_data), encoding="utf-8")

    assert load_api_states(states_file, VALID_API_STATES) == {}


def test_load_api_states_file_not_found(tmp_path):
    states_file = tmp_path / "nonexistent.json"
    result = load_api_states(states_file, VALID_API_STATES)

    assert result == {}


def test_load_api_states_os_error(tmp_path, monkeypatch):
    states_file = tmp_path / "api_states.json"

    monkeypatch.setattr(
        "runtime_state.state_manager.open",
        lambda *args, **kwargs: (_ for _ in ()).throw(OSError("Permission denied")),
        raising=False,
    )

    with patch("runtime_state.state_manager.logger.error") as mock_log:
        result = load_api_states(states_file, VALID_API_STATES)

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
def test_load_api_states_invalid_entry(tmp_path, states):
    states_file = tmp_path / "states.json"
    states_file.write_text("{}", encoding="utf-8")

    with (
        patch("api_monitor.json.load", return_value=states),
        patch("runtime_state.state_manager.logger.error") as mock_log,
    ):
        result = load_api_states(states_file, VALID_API_STATES)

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

    result = load_api_states(states_file, VALID_API_STATES)

    expected_states = {hash_url(url): state for url, state in states.items()}

    assert result == expected_states


def test_load_api_states_existing_hash(tmp_path, monkeypatch):
    url = "https://example.com"
    url_key = hash_url(url)

    states = {url_key: "Healthy"}

    states_file = tmp_path / "states.json"
    states_file.write_text(json.dumps(states), encoding="utf-8")

    monkeypatch.setattr("api_monitor.states_path", states_file)

    result = load_api_states(states_file, VALID_API_STATES)

    assert result == states


def test_load_api_states_invalid_key(tmp_path, monkeypatch):
    states = {"invalid-key": "Healthy"}

    states_file = tmp_path / "states.json"
    states_file.write_text(json.dumps(states), encoding="utf-8")

    monkeypatch.setattr("api_monitor.states_path", states_file)

    result = load_api_states(states_file, VALID_API_STATES)

    assert result == {}


def test_load_api_states_invalid_state(tmp_path, monkeypatch):
    states_file = tmp_path / "api_states.json"
    states_file.write_text(
        json.dumps({"https://example.com": "Unknown"}),
        encoding="utf-8",
    )

    monkeypatch.setattr("api_monitor.states_path", states_file)

    assert load_api_states(states_file, VALID_API_STATES) == {}


def test_load_performance_states_normalizes_uppercase_hash(tmp_path):
    states_file = tmp_path / "api_performance_states.json"
    uppercase_hash = "A" * 64

    states_file.write_text(
        json.dumps({uppercase_hash: "Slow"}),
        encoding="utf-8",
    )

    result = load_performance_states(states_file)

    assert result == {"a" * 64: "Slow"}


def test_load_performance_states_invalid_json(tmp_path, monkeypatch):
    states_file = tmp_path / "api_performance_states.json"
    states_file.write_text("{invalid json", encoding="utf-8")

    monkeypatch.setattr("api_monitor.performance_states_path", states_file)

    assert load_performance_states(states_file) == {}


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

    assert load_performance_states(states_file) == {}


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
        patch("runtime_state.state_manager.logger.error") as mock_log,
    ):
        result = load_performance_states(states_file)

    assert result == {}
    mock_log.assert_called_once()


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

    result = load_performance_states(states_file)

    expected_states = {hash_url(url): state for url, state in states.items()}

    assert result == expected_states


def test_load_performance_states_file_not_found(tmp_path, monkeypatch):
    states_file = tmp_path / "nonexistent.json"

    result = load_performance_states(states_file)

    assert result == {}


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

    result = load_performance_states(states_file)

    assert result == states


def test_load_performance_states_invalid_key(tmp_path, monkeypatch):
    states = {"invalid-key": "Slow"}

    states_file = tmp_path / "performance_states.json"
    states_file.write_text(json.dumps(states), encoding="utf-8")

    monkeypatch.setattr(
        "api_monitor.performance_states_path",
        states_file,
    )

    result = load_performance_states(states_file)

    assert result == {}


def test_save_api_states(tmp_path):
    states_file = tmp_path / "api_states.json"

    states = {
        "https://example.com": "Healthy",
    }

    with patch("runtime_state.state_manager.save_json_atomic") as mock_save:
        save_api_states(states_file, states)

    mock_save.assert_called_once_with(states_file, states)


def test_save_performance_states(tmp_path):
    states_file = tmp_path / "api_states.json"

    states = {
        "https://example.com": "Slow",
    }

    with patch("runtime_state.state_manager.save_json_atomic") as mock_save:
        save_performance_states(states_file, states)

    mock_save.assert_called_once_with(states_file, states)
