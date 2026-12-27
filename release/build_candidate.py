import argparse
import json
import re
import subprocess
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

PROJECT_DIR = Path(__file__).resolve().parents[1]
ARTIFACTS_DIR = PROJECT_DIR / "release" / "artifacts"
DOCKERFILE = PROJECT_DIR / "Dockerfile"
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


def get_git_metadata():
    """Collect Git repository metadata."""

    commit = run_command(["git", "rev-parse", "HEAD"])
    branch = run_command(["git", "branch", "--show-current"])
    status = run_command(["git", "status", "--porcelain"])

    if commit.returncode != 0 or branch.returncode != 0 or status.returncode != 0:
        raise RuntimeError("Unable to retrieve Git metadata.")

    return {
        "git_commit": commit.stdout.strip(),
        "git_branch": branch.stdout.strip(),
        "git_dirty": bool(status.stdout.strip()),
    }


def validate_git_state(git_metadata, allow_dirty=False):
    """Validate Git working tree before building a candidate."""

    if git_metadata["git_dirty"] and not allow_dirty:
        raise RuntimeError(
            "Git working tree is not clean. "
            "Commit or stash changes, or use --allow-dirty for local testing."
        )


def create_candidate_identity(git_metadata, tag_suffix=None):
    """Generate a unique candidate tag and artifact directory."""

    now = datetime.now(UTC)
    timestamp = now.strftime("%Y%m%d-%H%M%S-%f")
    created_at = now.isoformat(timespec="seconds").replace("+00:00", "Z")
    git_sha = git_metadata["git_commit"][:7]

    tag = f"candidate-{timestamp}-{git_sha}"

    if tag_suffix:
        tag = f"{tag}-{tag_suffix}"

    candidate_tag = f"{IMAGE_NAME}:{tag}"
    artifact_dir = ARTIFACTS_DIR / tag

    artifact_dir.mkdir(parents=True, exist_ok=False)

    return candidate_tag, artifact_dir, created_at


def build_docker_image(candidate_tag, git_metadata, created_at, dockerfile):
    """Build a Docker candidate image with traceability labels."""

    command = [
        "docker",
        "build",
        "--pull",
        "--no-cache",
        "--label",
        f"org.opencontainers.image.revision={git_metadata['git_commit']}",
        "--label",
        f"org.opencontainers.image.created={created_at}",
        "--tag",
        candidate_tag,
        "--file",
        str(dockerfile),
        str(PROJECT_DIR),
    ]

    return run_command(command)


def get_image_id(candidate_tag):
    """Retrieve the immutable local Docker image ID."""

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
        raise RuntimeError(
            f"Unable to inspect candidate image: {result.stderr.strip()}"
        )

    image_id = result.stdout.strip()

    if not image_id.startswith("sha256:"):
        raise RuntimeError("Valid local image ID is unavailable.")

    return image_id


def save_build_report(artifact_dir, report):
    """Save candidate build metadata as JSON."""

    report_path = artifact_dir / "build-report.json"

    with report_path.open("w", encoding="utf-8") as file:
        json.dump(report, file, indent=4)

    return report_path


def save_image_id(artifact_dir, image_id):
    """Save the immutable local image ID."""

    image_id_path = artifact_dir / "image-id.txt"
    image_id_path.write_text(image_id + "\n", encoding="utf-8")

    return image_id_path


def parse_args():
    """Parse command-line arguments."""

    parser = argparse.ArgumentParser(description="Build a Docker candidate image.")

    parser.add_argument(
        "--allow-dirty",
        action="store_true",
        help="Allow building from a dirty Git working tree.",
    )

    parser.add_argument(
        "--dockerfile",
        type=Path,
        default=DOCKERFILE,
        help="Path to the Dockerfile.",
    )

    parser.add_argument(
        "--tag-suffix",
        type=str,
        help="Optional suffix to distinguish candidate tags.",
    )

    return parser.parse_args()


def validate_tag_suffix(tag_suffix):
    """Validate optional Docker tag suffix."""

    if tag_suffix is None:
        return

    if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]{0,93}", tag_suffix):
        raise ValueError("Invalid Docker tag suffix.")


def validate_dockerfile(dockerfile):
    """Validate the Dockerfile path."""

    if not dockerfile.is_absolute():
        dockerfile = PROJECT_DIR / dockerfile

    dockerfile = dockerfile.resolve()

    if not dockerfile.is_file():
        raise FileNotFoundError(f"Dockerfile not found: {dockerfile}")

    try:
        dockerfile.relative_to(PROJECT_DIR)
    except ValueError:
        raise ValueError("Dockerfile must be located inside the project directory.")

    return dockerfile


def build_candidate(args):
    """Execute the complete candidate build workflow."""

    start_time = time.perf_counter()
    artifact_dir = None

    report = {
        "candidate_tag": None,
        "git_commit": None,
        "git_branch": None,
        "git_dirty": None,
        "build_timestamp_utc": None,
        "dockerfile": None,
        "build_status": "failed",
        "image_id": None,
        "build_duration_seconds": None,
        "error_message": None,
    }

    try:
        git_metadata = get_git_metadata()
        validate_git_state(git_metadata, args.allow_dirty)
        validate_tag_suffix(args.tag_suffix)

        candidate_tag, artifact_dir, created_at = create_candidate_identity(
            git_metadata,
            args.tag_suffix,
        )

        report.update(
            {
                "candidate_tag": candidate_tag,
                **git_metadata,
                "build_timestamp_utc": created_at,
            }
        )

        dockerfile = validate_dockerfile(args.dockerfile)
        report["dockerfile"] = str(dockerfile.relative_to(PROJECT_DIR))

        result = build_docker_image(
            candidate_tag,
            git_metadata,
            created_at,
            dockerfile,
        )

        if result.stdout:
            print(result.stdout)

        if result.returncode != 0:
            raise RuntimeError(result.stderr.strip() or "Docker build failed.")

        image_id = get_image_id(candidate_tag)
        save_image_id(artifact_dir, image_id)

        report["image_id"] = image_id
        report["build_status"] = "success"

    except Exception as error:  # noqa: BLE001
        report["error_message"] = str(error)
        print(f"Candidate build failed: {error}", file=sys.stderr)

    finally:
        report["build_duration_seconds"] = round(
            time.perf_counter() - start_time,
            2,
        )

        if artifact_dir is not None:
            try:
                save_build_report(artifact_dir, report)
            except OSError as error:
                print(
                    f"Failed to save build report: {error}",
                    file=sys.stderr,
                )
                report["build_status"] = "failed"
                report["error_message"] = (
                    f"{report['error_message']}; " if report["error_message"] else ""
                ) + f"Failed to save build report: {error}"

    return 0 if report["build_status"] == "success" else 1


def main():
    """Run the candidate build process."""

    args = parse_args()
    return build_candidate(args)


if __name__ == "__main__":
    sys.exit(main())
