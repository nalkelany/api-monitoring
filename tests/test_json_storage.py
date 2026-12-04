import json
import pytest

from pathlib import Path
from unittest.mock import patch
from api_monitor import save_json_atomic
from data_persistence.json_storage import save_json_atomic


def test_save_json_atomic_success(tmp_path):
    file_path = tmp_path / "test.json"
    data = {"status": "Healthy"}

    save_json_atomic(file_path, data)

    with open(file_path, "r", encoding="utf-8") as file:
        saved_data = json.load(file)

    assert saved_data == data
    assert not file_path.with_suffix(".tmp").exists()


def test_save_json_atomic_preserves_original_on_failure(tmp_path, monkeypatch):
    file_path = tmp_path / "test.json"
    original_data = {"status": "Healthy"}

    file_path.write_text(json.dumps(original_data), encoding="utf-8")

    def mock_replace(source, destination):
        raise OSError("Simulated write failure")

    monkeypatch.setattr("api_monitor.os.replace", mock_replace)

    with pytest.raises(OSError, match="Simulated write failure"):
        save_json_atomic(file_path, {"status": "Failed"})

    saved_data = json.loads(file_path.read_text(encoding="utf-8"))

    assert saved_data == original_data


def test_save_json_atomic_temp_cleanup_error(tmp_path, monkeypatch):

    report_path = tmp_path / "report.json"

    original_unlink = Path.unlink

    def mock_unlink(self, *args, **kwargs):
        if self.suffix == ".tmp":
            raise OSError("Permission denied")
        return original_unlink(self, *args, **kwargs)

    monkeypatch.setattr(Path, "unlink", mock_unlink)

    with patch("api_monitor.logging.warning") as mock_log:
        save_json_atomic(report_path, {"status": "Healthy"})

    assert report_path.exists()
    mock_log.assert_called_once()
    assert "Failed to remove temporary file" in mock_log.call_args.args[0]
