import json
import os
import logging


def save_json_atomic(file_path, data):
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
            logging.warning(
                "Failed to remove temporary file %s: %s",
                temp_path,
                error,
            )
