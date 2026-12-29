import argparse
import json
import re
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parents[1]
ARTIFACTS_DIR = PROJECT_DIR / "release" / "artifacts"
IMAGE_NAME = "api-monitoring"
DEFAULT_PRODUCTION_VERSION = "1.0.0"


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


def validate_version(version):
    """Validate production version using Semantic Versioning."""

    pattern = r"(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)"

    if len(version) > 128:
        raise ValueError("Production version exceeds Docker tag length limit.")

    if not re.fullmatch(pattern, version):
        raise ValueError("Invalid version. Expected format: MAJOR.MINOR.PATCH.")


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


def run_candidate_validation(candidate_dir):
    """Run candidate validation before promotion."""

    validator_path = PROJECT_DIR / "release" / "validate_candidate.py"

    result = run_command(
        [
            sys.executable,
            str(validator_path),
            "--candidate-dir",
            str(candidate_dir),
        ]
    )

    if result.stdout:
        print(result.stdout)

    if result.returncode != 0:
        raise RuntimeError(
            f"Candidate validation failed. Promotion aborted: {result.stderr.strip()}"
        )


def resolve_candidate_dir(candidate_dir):
    """Resolve and validate the candidate artifact directory."""

    if not candidate_dir.is_absolute():
        candidate_dir = PROJECT_DIR / candidate_dir

    candidate_dir = candidate_dir.resolve()
    artifacts_dir = ARTIFACTS_DIR.resolve()

    try:
        candidate_dir.relative_to(artifacts_dir)
    except ValueError:
        raise ValueError("Candidate directory must be inside release/artifacts.")

    if not candidate_dir.is_dir():
        raise FileNotFoundError("Candidate directory not found.")

    return candidate_dir


def ensure_version_tag_available(version):
    """Prevent overwriting an existing production version tag."""

    production_tag = f"{IMAGE_NAME}:{version}"

    result = run_command(
        [
            "docker",
            "image",
            "ls",
            "--format",
            "{{.Repository}}:{{.Tag}}",
        ]
    )

    if result.returncode != 0:
        raise RuntimeError(f"Unable to list Docker images: {result.stderr.strip()}")

    if production_tag in result.stdout.splitlines():
        raise RuntimeError(f"Production version already exists: {production_tag}")


def tag_candidate(candidate_tag, production_tag):
    """Promote candidate image by assigning a production tag."""

    result = run_command(
        [
            "docker",
            "image",
            "tag",
            candidate_tag,
            production_tag,
        ]
    )

    if result.returncode != 0:
        raise RuntimeError(f"Failed to tag candidate image: {result.stderr.strip()}")


def get_image_id(image_tag):
    """Retrieve the immutable Docker image ID."""

    result = run_command(
        [
            "docker",
            "image",
            "inspect",
            image_tag,
            "--format",
            "{{.Id}}",
        ]
    )

    if result.returncode != 0:
        raise RuntimeError(
            f"Unable to inspect image {image_tag}: {result.stderr.strip()}"
        )

    image_id = result.stdout.strip()

    if not re.fullmatch(r"sha256:[a-f0-9]{64}", image_id):
        raise ValueError(f"Invalid image ID for {image_tag}.")

    return image_id


def save_promotion_report(candidate_dir, report):
    """Save production promotion metadata."""

    report_path = candidate_dir / "promotion-report.json"
    temporary_path = candidate_dir / "promotion-report.json.tmp"

    with temporary_path.open("w", encoding="utf-8") as file:
        json.dump(report, file, indent=4)
        file.write("\n")

    temporary_path.replace(report_path)

    return report_path


def parse_args():
    """Parse command-line arguments."""

    parser = argparse.ArgumentParser(
        description="Promote a validated Docker candidate."
    )

    parser.add_argument(
        "--candidate-dir",
        type=Path,
        required=True,
        help="Path to the candidate artifact directory.",
    )

    parser.add_argument(
        "--version",
        type=str,
        default=DEFAULT_PRODUCTION_VERSION,
        help="Production version (default: 1.0.0).",
    )

    parser.add_argument(
        "--update-latest",
        action="store_true",
        help="Also update the latest production tag.",
    )

    return parser.parse_args()


def promote_candidate(args):
    """Execute the candidate promotion workflow."""

    candidate_dir = resolve_candidate_dir(args.candidate_dir)
    validate_version(args.version)

    report, expected_image_id = load_candidate_artifacts(candidate_dir)

    candidate_tag = report["candidate_tag"]
    production_tag = f"{IMAGE_NAME}:{args.version}"
    latest_tag = f"{IMAGE_NAME}:latest"

    promotion_report = {
        "candidate_tag": candidate_tag,
        "production_tag": production_tag,
        "latest_updated": False,
        "production_tag_created": False,
        "git_commit": report.get("git_commit"),
        "image_id": expected_image_id,
        "promotion_timestamp_utc": (
            datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")
        ),
        "promotion_status": "in_progress",
        "error_message": None,
    }

    save_promotion_report(candidate_dir, promotion_report)

    try:
        run_candidate_validation(candidate_dir)
        ensure_version_tag_available(args.version)

        candidate_image_id = get_image_id(candidate_tag)

        if candidate_image_id != expected_image_id:
            raise ValueError("Candidate image ID mismatch. Promotion aborted.")

        tag_candidate(candidate_tag, production_tag)
        promotion_report["production_tag_created"] = True

        production_image_id = get_image_id(production_tag)

        if production_image_id != expected_image_id:
            raise RuntimeError("Production image ID mismatch after promotion.")

        if args.update_latest:
            tag_candidate(production_tag, latest_tag)
            promotion_report["latest_updated"] = True

            latest_image_id = get_image_id(latest_tag)

            if latest_image_id != expected_image_id:
                raise RuntimeError("Latest image ID mismatch after promotion.")

        promotion_report["promotion_status"] = "success"

    except Exception as error:
        promotion_report["promotion_status"] = "failed"
        promotion_report["error_message"] = str(error)

        save_promotion_report(candidate_dir, promotion_report)
        raise

    save_promotion_report(candidate_dir, promotion_report)

    print(f"Promotion successful: {production_tag}")
    return 0


def main():
    """Run the candidate promotion process."""

    args = parse_args()

    try:
        return promote_candidate(args)
    except (OSError, TypeError, ValueError, RuntimeError, KeyError) as error:
        print(f"Promotion failed: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
