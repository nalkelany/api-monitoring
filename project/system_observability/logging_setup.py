import json
import logging
import os
from datetime import datetime
from logging.handlers import RotatingFileHandler
from pathlib import Path

logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parents[2]
PROJECT_DIR = BASE_DIR / "project"
CONFIG_PATH = PROJECT_DIR / "config.json"

class CustomRotatingFileHandler(RotatingFileHandler):

    def shouldRollover(self, record):
        """Determine whether the current log record requires log rotation.

        Args:
            record (logging.LogRecord): Log record to evaluate.

        Returns:
            bool: True if the log file should be rotated, otherwise False.
        """

        if self.backupCount == 0:
            return False

        return super().shouldRollover(record)

    def doRollover(self):
        """Rotate the current log file and enforce backup retention.

        Archives the current log using a timestamp, removes older archives
        when the backup limit is exceeded, and reopens the active log file.

        Raises:
            OSError: If log rotation or file reopening fails.
        """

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
                    logger.error(
                        "Failed to reopen log file after rotation failure: %s",
                        reopen_error,
                    )

            raise

        else:
            if not self.delay:
                self.stream = self._open()


def validate_logging_config(config):
    """Validate the required logging configuration settings.

    Args:
        config (dict): Logging configuration dictionary.

    Raises:
        ValueError: If required keys are missing or values are invalid.
    """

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

    if not isinstance(config["level"], str) or config["level"] not in valid_levels:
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
    """Initialize application logging from the project configuration.

    Loads and validates logging settings, verifies the log path,
    creates the log directory, and configures file and console handlers.

    Raises:
        RuntimeError: If the configuration file is missing or invalid.
        ValueError: If the configuration or log path is invalid.
        OSError: If log directory or file creation fails.
    """

    try:
        config_path = Path(os.getenv("API_MONITOR_CONFIG", CONFIG_PATH))
        with open(config_path, "r", encoding="utf-8") as file:
            config = json.load(file)

        if not isinstance(config, dict):
            raise ValueError(  # noqa: TRY004
                "Configuration root must be a JSON object."
            )

        if "logging" not in config:
            raise KeyError("logging")

        logging_config = config["logging"]

        if not isinstance(logging_config, dict):
            raise ValueError(  # noqa: TRY004
                "Logging configuration must be a JSON object."
            )

        validate_logging_config(logging_config)

    except FileNotFoundError:
        raise RuntimeError(f"Configuration file not found: {config_path}")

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

    formatter = logging.Formatter(
        fmt=logging_config["format"],
        datefmt=logging_config["date_format"],
    )

    file_handler = CustomRotatingFileHandler(
        log_path,
        maxBytes=logging_config["max_bytes"],
        backupCount=logging_config["backup_count"],
        encoding="utf-8",
    )

    console_handler = logging.StreamHandler()

    file_handler.setFormatter(formatter)
    console_handler.setFormatter(formatter)

    logging.basicConfig(
        level=logging_config["level"],
        handlers=[console_handler, file_handler],
        force=True,
    )
