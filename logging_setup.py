import json
import logging
import os
from pathlib import Path
from logging.handlers import RotatingFileHandler
from datetime import datetime

BASE_DIR = Path(__file__).resolve().parent
CONFIG_PATH = BASE_DIR / "config.json"


class CustomRotatingFileHandler(RotatingFileHandler):

    def shouldRollover(self, record):
        if self.backupCount == 0:
            return False

        return super().shouldRollover(record)

    def doRollover(self):
        if self.stream:
            self.stream.close()
            self.stream = None

        log_path = Path(self.baseFilename)

        try:
            if log_path.exists():
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
                archive_name = f"{log_path.stem}_{timestamp}{log_path.suffix}"
                archive_path = log_path.parent / archive_name

                os.replace(log_path, archive_path)

            if self.backupCount > 0:
                archived_logs = sorted(
                    log_path.parent.glob(f"{log_path.stem}_*{log_path.suffix}"),
                    reverse=True,
                )

                for old_log in archived_logs[self.backupCount :]:
                    old_log.unlink()

        except OSError:

            if not self.delay:
                try:
                    self.stream = self._open()
                except OSError as reopen_error:
                    logging.error(
                        "Failed to reopen log file after rotation failure: %s",
                        reopen_error,
                    )

            raise

        else:
            if not self.delay:
                self.stream = self._open()


def validate_logging_config(config):
    required_keys = (
        "level",
        "format",
        "date_format",
        "log_file",
        "max_bytes",
        "backup_count",
    )

    for key in required_keys:
        if key not in config:
            raise ValueError(f"Missing logging configuration: {key}")

    valid_levels = ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL")

    if (
        not isinstance(config["level"], str)
        or config["level"] not in valid_levels
    ):
        raise ValueError("Invalid logging level.")

    for key in ("format", "date_format", "log_file"):
        if not isinstance(config[key], str) or not config[key].strip():
            raise ValueError(f"{key} must be a non-empty string.")

    if (
        isinstance(config["max_bytes"], bool)
        or not isinstance(config["max_bytes"], int)
        or config["max_bytes"] <= 0
    ):
        raise ValueError("max_bytes must be a positive integer.")

    if (
        isinstance(config["backup_count"], bool)
        or not isinstance(config["backup_count"], int)
        or config["backup_count"] < 0
    ):
        raise ValueError("backup_count must be a non-negative integer.")


def setup_logging():

    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as file:
            config = json.load(file)

        if not isinstance(config, dict):
            raise ValueError("Configuration root must be a JSON object.")

        if "logging" not in config:
            raise KeyError("logging")

        logging_config = config["logging"]

        if not isinstance(logging_config, dict):
            raise ValueError("Logging configuration must be a JSON object.")

        validate_logging_config(logging_config)

    except FileNotFoundError:
        raise RuntimeError(f"Configuration file not found: {CONFIG_PATH}")

    except json.JSONDecodeError as error:
        raise RuntimeError(f"Invalid JSON configuration: {error}")

    except KeyError as error:
        raise RuntimeError(f"Missing logging configuration key: {error}")

    log_path = (BASE_DIR / logging_config["log_file"]).resolve()

    try:
        log_path.relative_to(BASE_DIR.resolve())
    except ValueError:
        raise ValueError("Log file must be inside the project directory.")

    log_path.parent.mkdir(parents=True, exist_ok=True)

    file_handler = CustomRotatingFileHandler(
        log_path,
        maxBytes=logging_config["max_bytes"],
        backupCount=logging_config["backup_count"],
        encoding="utf-8",
    )

    console_handler = logging.StreamHandler()

    formatter = logging.Formatter(
        fmt=logging_config["format"],
        datefmt=logging_config["date_format"],
    )

    file_handler.setFormatter(formatter)
    console_handler.setFormatter(formatter)

    logging.basicConfig(
        level=logging_config["level"],
        handlers=[console_handler, file_handler],
        force=True,
    )
