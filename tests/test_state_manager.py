import json

from runtime_state.state_manager import (
    load_api_states,
    load_performance_states,
)


def test_load_api_states_normalizes_uppercase_hash(tmp_path):
    file_path = tmp_path / "api_states.json"
    uppercase_hash = "A" * 64

    file_path.write_text(
        json.dumps({uppercase_hash: "Healthy"}),
        encoding="utf-8",
    )

    result = load_api_states(file_path, {"Healthy", "Timeout"})

    assert result == {"a" * 64: "Healthy"}


def test_load_performance_states_normalizes_uppercase_hash(tmp_path):
    file_path = tmp_path / "api_performance_states.json"
    uppercase_hash = "A" * 64

    file_path.write_text(
        json.dumps({uppercase_hash: "Slow"}),
        encoding="utf-8",
    )

    result = load_performance_states(file_path)

    assert result == {"a" * 64: "Slow"}
