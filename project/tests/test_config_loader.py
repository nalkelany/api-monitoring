import json

import pytest

from app_configuration.config_loader import load_config


def test_load_config_file_not_found(tmp_path):
    config_path = tmp_path / "missing_config.json"

    with pytest.raises(FileNotFoundError):
        load_config(config_path)


def test_load_config_invalid_json(tmp_path):
    config_path = tmp_path / "invalid_config.json"
    config_path.write_text("{ invalid json }", encoding="utf-8")

    with pytest.raises(json.JSONDecodeError):
        load_config(config_path)


def test_load_config_valid_json(tmp_path):
    config_path = tmp_path / "config.json"
    expected_config = {
        "timeout": 5,
        "slow_response_threshold_ms": 2000,
        "urls": ["https://example.com"],
    }

    config_path.write_text(
        json.dumps(expected_config),
        encoding="utf-8",
    )

    result = load_config(config_path)

    assert result == expected_config
