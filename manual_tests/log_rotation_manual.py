import logging
import sys
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from logging_setup import CustomRotatingFileHandler

log_dir = Path("manual_tests/log_rotation_test")
log_dir.mkdir(parents=True, exist_ok=True)

log_file = log_dir / "rotation_test.log"

handler = CustomRotatingFileHandler(
    log_file, maxBytes=200, backupCount=5, encoding="utf-8"
)

logger = logging.getLogger("rotation_test")
logger.setLevel(logging.INFO)
logger.propagate = False
logger.addHandler(handler)

for i in range(20):
    logger.info("Log Rotation Test - Entry number %s", i)

handler.close()
logger.removeHandler(handler)

print("Log rotation test completed.")
