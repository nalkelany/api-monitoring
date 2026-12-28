import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parents[1]
IMAGE_NAME = "api-monitoring"


def run_command(command, cwd=PROJECT_DIR):
    """Execute a subprocess command and return its result."""

    return subprocess.run(
        command,
        cwd=cwd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )


def load_candidate_artifacts(candidate_dir):
    """Load candidate build report and image ID."""

    report_path = candidate_dir / "build-report.json"
    image_id_path = candidate_dir / "image-id.txt"

    if not report_path.is_file():
        raise FileNotFoundError("Candidate build report not found.")

    if not image_id_path.is_file():
        raise FileNotFoundError("Candidate image ID file not found.")

    with report_path.open("r", encoding="utf-8") as file:
        report = json.load(file)

    if not isinstance(report, dict):
        raise TypeError("Candidate build report must be a JSON object.")

    image_id = image_id_path.read_text(encoding="utf-8").strip()

    return report, image_id


def validate_build_report(report, image_id):
    """Validate candidate build report metadata."""

    required_fields = {
        "candidate_tag",
        "git_commit",
        "git_branch",
        "git_dirty",
        "build_timestamp_utc",
        "dockerfile",
        "build_status",
        "image_id",
        "build_duration_seconds",
        "error_message",
    }

    missing_fields = required_fields - report.keys()

    if missing_fields:
        raise ValueError(f"Missing report fields: {', '.join(sorted(missing_fields))}")

    string_fields = (
        "candidate_tag",
        "git_commit",
        "git_branch",
        "build_timestamp_utc",
        "dockerfile",
        "build_status",
        "image_id",
    )

    for field in string_fields:
        if not isinstance(report[field], str):
            raise TypeError(f"Invalid report field type: {field}")

    if not isinstance(report["git_dirty"], bool):
        raise TypeError("Invalid Git dirty status.")

    if not isinstance(report["build_duration_seconds"], (int, float)) or isinstance(
        report["build_duration_seconds"], bool
    ):
        raise TypeError("Invalid build duration.")

    if not isinstance(image_id, str):
        raise TypeError("Invalid image ID.")

    if report["build_status"] != "success":
        raise ValueError("Candidate build was not successful.")

    if report["git_dirty"] is not False:
        raise ValueError("Candidate was not built from a clean Git tree.")

    if report["error_message"] is not None:
        raise ValueError("Candidate report contains a build error.")

    if report["image_id"] != image_id:
        raise ValueError("Image ID mismatch between candidate artifacts.")

    if not re.fullmatch(r"sha256:[a-f0-9]{64}", image_id):
        raise ValueError("Invalid candidate image ID.")

    if not re.fullmatch(r"[a-f0-9]{40}", report["git_commit"]):
        raise ValueError("Invalid Git commit SHA.")

    if not re.fullmatch(
        rf"{re.escape(IMAGE_NAME)}:candidate-[A-Za-z0-9_][A-Za-z0-9_.-]*",
        report["candidate_tag"],
    ):
        raise ValueError("Invalid candidate image tag.")


def validate_docker_image(candidate_tag, expected_image_id):
    """Verify that the Docker image exists and matches the expected ID."""

    result = run_command(
        [
            "docker",
            "image",
            "inspect",
            candidate_tag,
            "--format",
            "{{.Id}}",
        ]
    )

    if result.returncode != 0:
        raise RuntimeError(f"Candidate Docker image not found: {result.stderr.strip()}")

    actual_image_id = result.stdout.strip()

    if actual_image_id != expected_image_id:
        raise ValueError("Docker image ID does not match candidate artifacts.")


def validate_image_security(candidate_tag):
    """Validate basic Docker image security settings."""

    result = run_command(
        [
            "docker",
            "image",
            "inspect",
            candidate_tag,
            "--format",
            "{{.Config.User}}",
        ]
    )

    if result.returncode != 0:
        raise RuntimeError(f"Unable to inspect image user: {result.stderr.strip()}")

    image_user = result.stdout.strip()

    image_uid = image_user.split(":", maxsplit=1)[0].strip()

    if not image_uid or image_uid.lower() == "root":
        raise ValueError("Candidate image is configured to run as root.")

    if image_uid.isdigit() and int(image_uid) == 0:
        raise ValueError("Candidate image is configured to run as root.")


def parse_args():
    """Parse command-line arguments."""

    parser = argparse.ArgumentParser(description="Validate a Docker candidate image.")

    parser.add_argument(
        "--candidate-dir",
        type=Path,
        required=True,
        help="Path to the candidate artifact directory.",
    )

    return parser.parse_args()


def validate_candidate(args):
    """Execute the complete candidate validation workflow."""

    try:
        candidate_dir = args.candidate_dir

        if not candidate_dir.is_absolute():
            candidate_dir = PROJECT_DIR / candidate_dir

        candidate_dir = candidate_dir.resolve()
        artifacts_dir = (PROJECT_DIR / "release" / "artifacts").resolve()

        try:
            candidate_dir.relative_to(artifacts_dir)
        except ValueError:
            raise ValueError("Candidate directory must be inside release/artifacts.")

        if not candidate_dir.is_dir():
            raise FileNotFoundError("Candidate directory not found.")

        report, image_id = load_candidate_artifacts(candidate_dir)

        validate_build_report(report, image_id)
        validate_docker_image(report["candidate_tag"], image_id)
        validate_image_security(report["candidate_tag"])

        print("Candidate validation passed.")
        return 0

    except (
        OSError,
        TypeError,
        ValueError,
        RuntimeError,
        json.JSONDecodeError,
    ) as error:
        print(f"Candidate validation failed: {error}", file=sys.stderr)
        return 1


def main():
    """Run the candidate validation process."""

    args = parse_args()
    return validate_candidate(args)


if __name__ == "__main__":
    sys.exit(main())
