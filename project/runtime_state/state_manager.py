import json
import logging

from app_configuration.url_validator import is_valid_url
from data_persistence.json_storage import save_json_atomic
from security_utilities.url_security import hash_url

logger = logging.getLogger(__name__)


def _normalize_state_key(key):
    """Normalize a state key by hashing a valid URL or validating an existing SHA-256 hash.

    Args:
        key (str): URL or 64-character hexadecimal hash.

    Returns:
        str: Normalized SHA-256 hash.

    Raises:
        ValueError: If the key is neither a valid URL nor a valid hash.
    """

    if is_valid_url(key):
        return hash_url(key)

    if len(key) == 64 and all(char in "0123456789abcdef" for char in key.lower()):
        return key.lower()

    raise ValueError("Invalid state key.")


def load_api_states(file_path, valid_api_states):
    """Load API states from JSON and migrate URL keys to SHA-256 hashes.

    Args:
        file_path (str | Path): Path to the API states JSON file.
        valid_api_states (iterable): Allowed API state values.

    Returns:
        dict: Validated API states indexed by hashed URLs.

    Note:
        Returns an empty dictionary if the file is missing or invalid.
    """

    try:
        with open(file_path, "r", encoding="utf-8") as file:
            states = json.load(file)

        if not isinstance(states, dict):
            raise TypeError("API states must be a dictionary.")

        migrated_states = {}

        for url, state in states.items():
            if not isinstance(url, str) or not isinstance(state, str):
                raise TypeError("Invalid API state entry.")

            if state not in valid_api_states:
                raise ValueError("Invalid API state entry.")

            url_key = _normalize_state_key(url)

            migrated_states[url_key] = state

        return migrated_states

    except FileNotFoundError:
        return {}

    except (json.JSONDecodeError, ValueError, TypeError) as error:
        logger.error("Invalid api_states.json: %s", error)
        return {}

    except OSError as error:
        logger.error("Could not read api_states.json: %s", error)
        return {}


def load_performance_states(file_path):
    """Load and validate API performance states from JSON.

    Args:
        file_path (str | Path): Path to the performance states JSON file.

    Returns:
        dict: Performance states indexed by hashed URLs.

    Note:
        Returns an empty dictionary if the file is missing or invalid.
    """

    try:
        with open(file_path, "r", encoding="utf-8") as file:
            states = json.load(file)

        if not isinstance(states, dict):
            raise TypeError("Performance states must be a dictionary.")

        migrated_states = {}

        for url, state in states.items():
            if not isinstance(url, str) or not isinstance(state, str):
                raise TypeError("Invalid performance state entry.")

            if state not in ("Normal", "Slow"):
                raise ValueError("Invalid performance state entry.")

            url_key = _normalize_state_key(url)

            migrated_states[url_key] = state

        return migrated_states

    except FileNotFoundError:
        return {}

    except (json.JSONDecodeError, ValueError, TypeError) as error:
        logger.error("Invalid api_performance_states.json: %s", error)
        return {}

    except OSError as error:
        logger.error("Could not read api_performance_states.json: %s", error)
        return {}


def save_performance_states(file_path, states):
    """Save API performance states to JSON atomically.

    Args:
        file_path (str | Path): Destination JSON file path.
        states (dict): Performance states to save.
    """

    save_json_atomic(file_path, states)


def save_api_states(file_path, states):
    """Save API availability states to JSON atomically.

    Args:
        file_path (str | Path): Destination JSON file path.
        states (dict): API states to save.
    """

    save_json_atomic(file_path, states)
