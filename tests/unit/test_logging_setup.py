import copy
import json
import logging

import pytest
from system_observability.logging_setup import (
    CustomRotatingFileHandler,
    setup_logging,
    validate_logging_config,
)


def test_log_rotation_backup_retention(tmp_path):
    log_file = tmp_path / "rotation_test.log"

    handler = CustomRotatingFileHandler(
        log_file,
        maxBytes=100,
        backupCount=3,
        encoding="utf-8",
    )

    logger = logging.getLogger("test_backup_retention")
    logger.setLevel(logging.INFO)
    logger.propagate = False
    logger.addHandler(handler)

    try:
        for i in range(20):
            logger.info("Log Rotation Test - Entry number %s", i)
    finally:
        logger.removeHandler(handler)
        handler.close()

    archived_logs = list(tmp_path.glob("rotation_test_*.log"))

    assert len(archived_logs) <= 3
    assert log_file.exists()


def test_log_rotation_recovers_after_os_replace_failure(tmp_path, monkeypatch):
    log_file = tmp_path / "rotation_test.log"

    handler = CustomRotatingFileHandler(
        log_file,
        maxBytes=100,
        backupCount=3,
        encoding="utf-8",
    )

    log_file.write_text("Existing log content", encoding="utf-8")

    def mock_replace(source, destination):
        raise OSError("Simulated rotation failure")

    monkeypatch.setattr("system_observability.logging_setup.os.replace", mock_replace)

    try:
        with pytest.raises(OSError, match="Simulated rotation failure"):
            handler.doRollover()

        assert handler.stream is not None
        assert not handler.stream.closed
    finally:
        handler.close()


def test_log_rotation_reopen_failure(tmp_path, monkeypatch):
    log_file = tmp_path / "rotation_test.log"

    handler = CustomRotatingFileHandler(
        log_file,
        maxBytes=100,
        backupCount=3,
        encoding="utf-8",
    )

    log_file.write_text("Existing log content", encoding="utf-8")

    def mock_replace(source, destination):
        raise OSError("Rotation failed")

    def mock_open():
        raise OSError("Reopen failed")

    monkeypatch.setattr("system_observability.logging_setup.os.replace", mock_replace)
    monkeypatch.setattr(handler, "_open", mock_open)

    try:
        with pytest.raises(OSError, match="Rotation failed"):
            handler.doRollover()
    finally:
        handler.stream = None
        handler.close()


VALID_LOGGING_CONFIG = {
    "level": "INFO",
    "format": "%(asctime)s | %(levelname)s | %(message)s",
    "date_format": "%Y-%m-%d %H:%M:%S",
    "log_file": "local_data/logs/api_monitor.log",
    "max_bytes": 5242880,
    "backup_count": 5,
}


@pytest.mark.parametrize(
    "key, invalid_value",
    [
        ("level", "INVALID"),
        ("format", ""),
        ("date_format", ""),
        ("log_file", ""),
        ("max_bytes", 0),
        ("max_bytes", -1),
        ("max_bytes", "1000"),
        ("max_bytes", True),
        ("backup_count", -1),
        ("backup_count", "5"),
        ("backup_count", False),
    ],
)
def test_validate_logging_config_invalid_values(key, invalid_value):
    config = copy.deepcopy(VALID_LOGGING_CONFIG)
    config[key] = invalid_value

    with pytest.raises(ValueError):
        validate_logging_config(config)


def test_validate_logging_config_valid():
    validate_logging_config(VALID_LOGGING_CONFIG)


@pytest.mark.parametrize(
    "missing_key",
    [
        "level",
        "format",
        "date_format",
        "log_file",
        "max_bytes",
        "backup_count",
    ],
)
def test_validate_logging_config_missing_keys(missing_key):
    config = copy.deepcopy(VALID_LOGGING_CONFIG)
    del config[missing_key]

    with pytest.raises(ValueError, match="Missing logging configuration"):
        validate_logging_config(config)


def test_validate_logging_config_zero_backup_count():
    config = copy.deepcopy(VALID_LOGGING_CONFIG)
    config["backup_count"] = 0

    validate_logging_config(config)


def test_setup_logging_missing_config(monkeypatch, tmp_path):
    missing_config = tmp_path / "missing_config.json"

    monkeypatch.setattr(
        "system_observability.logging_setup.CONFIG_PATH", missing_config
    )

    with pytest.raises(RuntimeError, match="Configuration file not found"):
        setup_logging()


def test_setup_logging_invalid_json(monkeypatch, tmp_path):
    config_file = tmp_path / "config.json"
    config_file.write_text("{invalid json", encoding="utf-8")

    monkeypatch.setattr("system_observability.logging_setup.CONFIG_PATH", config_file)

    with pytest.raises(RuntimeError, match="Invalid JSON configuration"):
        setup_logging()


def test_setup_logging_missing_logging_section(monkeypatch, tmp_path):
    config_file = tmp_path / "config.json"
    config_file.write_text(
        '{"timeout": 2}',
        encoding="utf-8",
    )

    monkeypatch.setattr("system_observability.logging_setup.CONFIG_PATH", config_file)

    with pytest.raises(RuntimeError, match="Missing logging configuration key"):
        setup_logging()


def test_setup_logging_directory_creation_failure(monkeypatch, tmp_path):
    config_file = tmp_path / "config.json"
    config = {"logging": VALID_LOGGING_CONFIG}
    config_file.write_text(json.dumps(config), encoding="utf-8")

    monkeypatch.setattr("system_observability.logging_setup.CONFIG_PATH", config_file)

    def mock_mkdir(*args, **kwargs):
        raise PermissionError("Access denied")

    monkeypatch.setattr("pathlib.Path.mkdir", mock_mkdir)

    with pytest.raises(PermissionError, match="Access denied"):
        setup_logging()


def test_setup_logging_file_creation_failure(monkeypatch, tmp_path):
    config_file = tmp_path / "config.json"
    config = {"logging": VALID_LOGGING_CONFIG}
    config_file.write_text(json.dumps(config), encoding="utf-8")

    monkeypatch.setattr("system_observability.logging_setup.CONFIG_PATH", config_file)
    monkeypatch.setattr(
        "system_observability.logging_setup.CustomRotatingFileHandler",
        lambda *args, **kwargs: (_ for _ in ()).throw(
            PermissionError("File access denied")
        ),
    )

    with pytest.raises(PermissionError, match="File access denied"):
        setup_logging()


@pytest.mark.parametrize(
    "invalid_config",
    [
        [],
        None,
        "invalid",
    ],
)
def test_setup_logging_invalid_root_structure(monkeypatch, tmp_path, invalid_config):
    config_file = tmp_path / "config.json"
    config_file.write_text(json.dumps(invalid_config), encoding="utf-8")

    monkeypatch.setattr("system_observability.logging_setup.CONFIG_PATH", config_file)

    with pytest.raises(ValueError, match="Configuration root must be a JSON object"):
        setup_logging()


@pytest.mark.parametrize(
    "invalid_logging",
    [
        [],
        None,
        "invalid",
    ],
)
def test_setup_logging_invalid_logging_structure(
    monkeypatch, tmp_path, invalid_logging
):
    config_file = tmp_path / "config.json"
    config_file.write_text(
        json.dumps({"logging": invalid_logging}),
        encoding="utf-8",
    )

    monkeypatch.setattr("system_observability.logging_setup.CONFIG_PATH", config_file)

    with pytest.raises(ValueError, match="Logging configuration must be a JSON object"):
        setup_logging()


def test_setup_logging_invalid_format(monkeypatch, tmp_path):
    config_file = tmp_path / "config.json"

    invalid_config = copy.deepcopy(VALID_LOGGING_CONFIG)
    invalid_config["format"] = "%(asctime"

    config_file.write_text(
        json.dumps({"logging": invalid_config}),
        encoding="utf-8",
    )

    monkeypatch.setattr("system_observability.logging_setup.CONFIG_PATH", config_file)

    with pytest.raises(ValueError):
        setup_logging()


def test_log_rotation_disabled_when_backup_count_is_zero(tmp_path):
    log_file = tmp_path / "no_rotation.log"

    handler = CustomRotatingFileHandler(
        log_file,
        maxBytes=50,
        backupCount=0,
        encoding="utf-8",
    )

    logger = logging.getLogger("test_no_rotation")
    logger.setLevel(logging.INFO)
    logger.propagate = False
    logger.addHandler(handler)

    try:
        for i in range(20):
            logger.info("Log entry number %s with enough text to exceed the limit", i)
    finally:
        logger.removeHandler(handler)
        handler.close()

    archived_logs = list(tmp_path.glob("no_rotation_*.log"))

    assert log_file.exists()
    assert len(archived_logs) == 0


def test_setup_logging_success(monkeypatch, tmp_path, capsys):
    config_file = tmp_path / "config.json"
    log_file = tmp_path / "test.log"

    config = copy.deepcopy(VALID_LOGGING_CONFIG)
    config["log_file"] = "test.log"

    config_file.write_text(
        json.dumps({"logging": config}),
        encoding="utf-8",
    )

    monkeypatch.setattr("system_observability.logging_setup.CONFIG_PATH", config_file)
    monkeypatch.setattr("system_observability.logging_setup.BASE_DIR", tmp_path)

    try:
        setup_logging()

        logger = logging.getLogger("test_logging_setup")
        logger.info("Logging setup test message")

        for handler in logging.getLogger().handlers:
            handler.flush()

        console_output = capsys.readouterr().err
        file_output = log_file.read_text(encoding="utf-8")

        assert "Logging setup test message" in console_output
        assert "Logging setup test message" in file_output

    finally:
        logging.shutdown()


def test_setup_logging_rejects_path_outside_base_dir(monkeypatch, tmp_path):
    config_file = tmp_path / "config.json"

    config = copy.deepcopy(VALID_LOGGING_CONFIG)
    config["log_file"] = "../outside.log"

    config_file.write_text(
        json.dumps({"logging": config}),
        encoding="utf-8",
    )

    monkeypatch.setattr("system_observability.logging_setup.CONFIG_PATH", config_file)
    monkeypatch.setattr("system_observability.logging_setup.BASE_DIR", tmp_path)

    with pytest.raises(ValueError, match="inside the project directory"):
        setup_logging()


def test_log_rotation_preserves_all_entries(tmp_path):
    log_file = tmp_path / "rotation_integrity.log"

    handler = CustomRotatingFileHandler(
        log_file,
        maxBytes=80,
        backupCount=20,
        encoding="utf-8",
    )

    logger = logging.getLogger("test_rotation_integrity")
    logger.setLevel(logging.INFO)
    logger.propagate = False
    logger.addHandler(handler)

    try:
        for i in range(20):
            logger.info("Unique log entry number %s", i)
    finally:
        handler.flush()
        logger.removeHandler(handler)
        handler.close()

    log_files = list(tmp_path.glob("rotation_integrity*.log"))

    all_content = "\n".join(file.read_text(encoding="utf-8") for file in log_files)

    for i in range(20):
        assert f"Unique log entry number {i}" in all_content
