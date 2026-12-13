import json
import logging
import os

logger = logging.getLogger(__name__)


def save_json_atomic(file_path, data):
    """Save data to a JSON file using an atomic replacement.

    Writes data to a temporary file, flushes it to disk,
    then replaces the destination file.

    Args:
        file_path (Path): Destination JSON file path.
        data (dict | list): Data to serialize as JSON.

    Raises:
        TypeError: If data cannot be serialized to JSON.
        OSError: If a file operation fails.
    """

    temp_path = file_path.with_suffix(".tmp")

    try:
        with open(temp_path, "w", encoding="utf-8") as file:
            json.dump(data, file, indent=4)
            file.flush()
            os.fsync(file.fileno())

        os.replace(temp_path, file_path)

    finally:
        try:
            temp_path.unlink(missing_ok=True)
        except OSError as error:
            logger.warning(
                "Failed to remove temporary file %s: %s",
                temp_path,
                error,
            )
