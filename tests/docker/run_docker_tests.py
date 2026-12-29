import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

TESTS_DIR = Path(__file__).resolve().parent
PROJECT_DIR = TESTS_DIR.parents[1]
COMPOSE_FILE = TESTS_DIR / "compose.alpine-test.yaml"
TEST_RUNS_DIR = TESTS_DIR / "test_runs"


def create_test_environment():
    """Create an isolated directory for the current test run."""

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    test_data_dir = TEST_RUNS_DIR / timestamp

    required_directories = [
        "runtime",
        "logs",
        "reports",
        "databases",
    ]

    for directory in required_directories:
        (test_data_dir / directory).mkdir(parents=True, exist_ok=True)

    print(f"Test run directory: {test_data_dir}")

    return test_data_dir


def run_docker_compose(test_data_dir):
    """Build images and execute Docker integration tests."""

    environment = os.environ.copy()
    environment["TEST_DATA_DIR"] = str(test_data_dir)

    command = [
        "docker",
        "compose",
        "-f",
        str(COMPOSE_FILE),
        "up",
        "--build",
        "--exit-code-from",
        "integration-validator",
    ]

    try:
        result = subprocess.run(
            command,
            cwd=PROJECT_DIR,
            env=environment,
            check=False,
        )

        return result.returncode

    except FileNotFoundError:
        print("Docker executable was not found.")
        return 1


def main():
    """Run the complete Docker test workflow."""

    test_data_dir = None
    exit_code = 1

    try:
        test_data_dir = create_test_environment()
        exit_code = run_docker_compose(test_data_dir)

        if exit_code == 0:
            print("Docker integration tests passed.")
        else:
            print(f"Docker integration tests failed. Exit code: {exit_code}")

    except OSError as error:
        print(f"Filesystem error: {error}")

    finally:
        if test_data_dir is not None:
            cleanup_docker_compose(test_data_dir)

    return exit_code


def cleanup_docker_compose(test_data_dir):
    """Stop containers and remove the Compose network."""

    environment = os.environ.copy()
    environment["TEST_DATA_DIR"] = str(test_data_dir)

    command = [
        "docker",
        "compose",
        "-f",
        str(COMPOSE_FILE),
        "down",
    ]

    result = subprocess.run(
        command,
        cwd=PROJECT_DIR,
        env=environment,
        check=False,
    )

    if result.returncode != 0:
        print(f"Docker cleanup failed. Exit code: {result.returncode}")


if __name__ == "__main__":
    sys.exit(main())
