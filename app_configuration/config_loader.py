import json


def load_config(config_path):
    """Load and parse a JSON configuration file.

    Args:
        config_path (str | Path): Path to the JSON configuration file.

    Returns:
        dict: Parsed configuration data.
    """

    with open(config_path, "r", encoding="utf-8") as file:
        return json.load(file)
