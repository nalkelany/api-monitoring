

# API Monitoring & Incident Intelligence

A Python-based API monitoring and incident intelligence application designed to monitor API availability, detect performance degradation, track state transitions, and deliver automated incident notifications.

The project combines API monitoring, security controls, persistent storage, structured logging, containerization, and automated testing in a modular architecture.

## 1. Features

### API Monitoring
- Monitor multiple HTTP API endpoints.
- Measure response times.
- Detect HTTP errors, timeouts, and connection failures.
- Classify API health states.
- Identify slow API responses.

### Incident Detection
- Track API availability state transitions.
- Detect performance degradation.
- Generate alerts when monitored API states change.
- Track notification delivery results.

### Notifications
- Batch notifications through Telegram.
- Email notifications.
- Sensitive information protection in notification messages.

### Reporting and Persistence
- Generate structured JSON monitoring reports.
- Store API monitoring states.
- Maintain performance state history.
- Persist monitoring results in SQLite.
- Use atomic JSON storage operations.

### Security
- URL validation and security checks.
- SSRF protection.
- Secure HTTP communication.
- Sensitive URL information redaction.
- Environment-based credential management.
- Non-root Docker execution.
- Restricted container capabilities and read-only filesystems.

### Observability
- Structured application logging.
- Automatic log rotation.
- Console and file logging.

### Testing and Visualization
- Automated unit tests.
- Docker integration tests.
- HTTPS certificate test fixtures.
- Grafana integration with SQLite.
- Test coverage reporting.

---

## 2. Project Architecture

The repository separates application source code, tests, runtime data, deployment configuration, release automation, and local development artifacts.

```text
api-monitoring/
│
├── .github/
│   └── workflows/
│       └── run-tests.yml
│
├── project/
│   ├── api_observer/
│   ├── app_configuration/
│   ├── data_persistence/
│   ├── grafana/
│   ├── notification_engine/
│   ├── runtime_state/
│   ├── security_utilities/
│   ├── system_observability/
│   ├── api_monitor.py
│   └── config.json
│
├── tests/
│   ├── unit/
│   │   ├── fixtures/
│   │   │   └── certificates/
│   │   └── test_*.py
│   │
│   └── docker/
│       ├── mock_services/
│       │   └── mock_api.py
│       ├── test_data/
│       │   └── config.test.json
│       ├── validators/
│       │   └── validate_integration.py
│       ├── test_runs/
│       ├── Dockerfile.alpine-test
│       ├── Dockerfile.mock-api
│       ├── compose.alpine-test.yaml
│       └── run_docker_tests.py
│
├── release/
│   ├── build_candidate.py
│   ├── validate_candidate.py
│   ├── promote_candidate.py
│   └── artifacts/
│
├── local_data/
│   ├── databases/
│   ├── logs/
│   ├── reports/
│   └── runtime/
│
├── local_environment/
│
├── .dockerignore
├── .gitignore
├── .pre-commit-config.yaml
├── compose.yaml
├── Dockerfile
├── pyproject.toml
├── README.md
├── requirements.in
├── requirements.lock
├── requirements.txt
└── requirements-dev.txt
```

### Directory Responsibilities

| Directory / File | Responsibility |
|---|---|
| `project/` | Application source code and configuration |
| `tests/unit/` | Automated Python unit tests and fixtures |
| `tests/docker/` | Docker integration testing environment |
| `tests/docker/mock_services/` | Mock services used by integration tests |
| `tests/docker/test_data/` | Integration test configuration |
| `tests/docker/validators/` | Integration test validation |
| `tests/docker/test_runs/` | Generated test execution data |
| `release/` | Docker candidate build, validation, and promotion automation |
| `release/artifacts/` | Candidate build and promotion reports |
| `local_data/` | Runtime databases, logs, reports, and state files |
| `local_environment/` | Local virtual environment and development caches |
| `Dockerfile` | Production application image definition |
| `compose.yaml` | Production Docker Compose configuration |
| `pyproject.toml` | Pytest, Ruff, and coverage configuration |
| `.pre-commit-config.yaml` | Git quality hooks |
| `.github/workflows/` | GitHub Actions quality gate |

Runtime data and local development artifacts are separated from application source code.

---

## 3. Technology Stack

| Technology | Purpose |
|---|---|
| Python 3.14 | Application development and testing |
| Requests | HTTP communication |
| urllib3 | HTTP connection handling |
| python-dotenv | Environment configuration |
| SQLite | Persistent monitoring history |
| JSON | Configuration and reports |
| Pytest | Automated testing |
| Pytest-Cov | Test coverage |
| Ruff | Code quality and linting |
| Docker | Containerization |
| Docker Compose | Container orchestration |
| Grafana | Monitoring visualization |
| GitHub Actions | Automated quality validation |

---

## 4. Requirements

- Python 3.14 for local development.
- pip.
- Git.
- Docker Desktop or Docker Engine with Docker Compose.
- A Telegram bot and email application credentials if notifications are enabled.

---

## 5. Installation

### 5.1 Clone the Repository

```powershell
git clone https://github.com/nalkelany/api-monitoring.git
cd api-monitoring
```

### 5.2 Create a Virtual Environment

```powershell
python -m venv local_environment/.venv
```

Activate it:

```powershell
.\local_environment\.venv\Scripts\Activate.ps1
```

### 5.3 Install Dependencies

Runtime dependencies:

```powershell
python -m pip install -r requirements.txt
```

Development and testing dependencies:

```powershell
python -m pip install -r requirements-dev.txt
```

---

## 6. Configuration

### 6.1 Application Configuration

Application configuration is maintained in:

```text
project/config.json
```

The configuration defines:

- API endpoint URLs.
- Request timeout.
- Slow response threshold.
- Security settings.
- Notification settings.
- Logging settings.

The application also supports an alternative configuration path through the `API_MONITOR_CONFIG` environment variable.

### 6.2 Environment Variables

Create a `.env` file in the repository root.

Configure the required notification credentials:

```env
TELEGRAM_BOT_TOKEN=your_telegram_bot_token
TELEGRAM_CHAT_ID=your_telegram_chat_id

YANDEX_EMAIL=your_email_address
YANDEX_APP_PASSWORD=your_application_password
```

Never commit `.env` or expose credentials in source code, logs, or public repositories.

The `.env` file is excluded from Git.

---

## 7. Running the Application

From the repository root:

```powershell
python project/api_monitor.py
```

The application executes a monitoring cycle:

1. Load and validate configuration.
2. Validate configured API URLs.
3. Check API availability.
4. Measure response times.
5. Detect state transitions.
6. Generate notifications when enabled.
7. Persist monitoring states.
8. Generate and save the monitoring report.

The monitoring application and database updater can also be executed through Docker Compose.

---

## 8. Docker

### 8.1 Production Docker Configuration

The production Docker files are located in the repository root:

- `Dockerfile`
- `compose.yaml`
- `.dockerignore`

The production image uses a pinned Python 3.15.3 Alpine base image.

Security configurations include:

- Non-root application user (UID 10001).
- Read-only container filesystem.
- All Linux capabilities dropped.
- `no-new-privileges` security option.
- Persistent runtime storage through `local_data/`.
- Dependency installation using `requirements.lock` and hashes.

### 8.2 Running with Docker Compose

A `.env` file must exist in the repository root.

Validate the Compose configuration:

```powershell
docker compose config --quiet
```

Build and execute:

```powershell
docker compose up --build
```

The Compose configuration runs two services:

- `api-monitoring`: Executes the monitoring cycle.
- `database-updater`: Updates the SQLite database after successful monitoring execution.

Both services complete their execution after processing the monitoring cycle.

### 8.3 Docker Integration Testing

Docker integration tests are maintained separately under:

```text
tests/docker/
```

The test environment includes:

- Mock API service.
- Alpine-based application test image.
- Isolated Docker network.
- Dedicated test configuration.
- Integration validation.
- Isolated runtime data for each execution.

Run the complete Docker integration workflow:

```powershell
python tests/docker/run_docker_tests.py
```

The runner handles:

1. Creating an isolated test data directory.
2. Building the required Docker images.
3. Starting the mock API.
4. Running API monitoring.
5. Running the database updater.
6. Validating reports, database records, and runtime states.
7. Stopping containers and removing the Compose network.

Generated test data is stored under:

```text
tests/docker/test_runs/
```

These runtime artifacts are excluded from Git.

---

## 9. Runtime Data

Runtime files are stored outside the application source directory.

| Location | Description |
|---|---|
| `local_data/logs/` | Application logs |
| `local_data/reports/` | Generated monitoring reports |
| `local_data/runtime/` | API availability and performance states |
| `local_data/databases/` | SQLite monitoring database |

The application creates the required runtime directories when needed.

---

## 10. Database and Grafana

The SQLite database is stored at:

```text
local_data/databases/api_monitoring.db
```

Grafana integration is configured through:

```text
project/grafana/docker-compose.yaml
```

Start Grafana from the repository root:

```powershell
docker compose -f project/grafana/docker-compose.yaml up -d
```

Grafana is exposed on:

```text
http://localhost:3000
```

The SQLite database is mounted into the Grafana container as read-only.

---

## 11. Testing

The project uses Pytest for automated unit testing.

### 11.1 Run the Complete Unit Test Suite

```powershell
python -m pytest tests/unit -q
```

### 11.2 Run a Specific Test Module

```powershell
python -m pytest tests/unit/test_api_checker.py -q
```

### 11.3 Run Tests with Coverage

```powershell
python -m pytest tests/unit --cov=project --cov-report=term-missing --cov-fail-under=95
```

### 11.4 Generate a Coverage Report

```powershell
coverage report
```

The configured minimum coverage threshold is 95%.

### 11.5 Docker Integration Tests

Run separately:

```powershell
python tests/docker/run_docker_tests.py
```

Unit tests and Docker integration tests are maintained as separate test workflows.

---

## 12. Code Quality and CI

### 12.1 Ruff

Ruff is used for Python linting.

Run:

```powershell
python -m ruff check project tests
```

### 12.2 Pre-commit and Pre-push

The project uses Git hooks to enforce code quality.

Configured checks:

| Hook | Stage | Validation |
|---|---|---|
| Ruff | Pre-commit | Lint application and test code |
| Ruff | Pre-push | Lint application and test code |
| Pytest with Coverage | Pre-push | Run unit tests and enforce minimum 95% coverage |

### 12.3 GitHub Actions

The workflow is located at:

```text
.github/workflows/run-tests.yml
```

It runs on:

- Push events.
- Pull request events.

The quality gate performs:

1. Repository checkout.
2. Python setup.
3. Development dependency installation.
4. Ruff validation.
5. Unit tests with coverage enforcement.

---

## 13. Docker Release Automation

The project includes a release automation workflow implemented in Python under `release/`.

### 13.1 Candidate Build

`release/build_candidate.py`

Responsibilities:

- Validate Git working tree status.
- Build a candidate Docker image.
- Use a unique candidate tag.
- Record Git metadata.
- Capture the Docker image ID.
- Generate a build report.
- Store artifacts under `release/artifacts/`.

### 13.2 Candidate Validation

`release/validate_candidate.py`

Responsibilities:

- Validate candidate build metadata.
- Verify the image ID.
- Inspect the Docker image.
- Validate non-root execution.
- Reject invalid candidates.

### 13.3 Production Promotion

`release/promote_candidate.py`

Responsibilities:

- Validate the candidate before promotion.
- Validate the production version tag.
- Promote the existing candidate image without rebuilding.
- Verify image identity before and after tagging.
- Optionally update the `latest` tag.
- Generate a promotion report.

### 13.4 Versioning Strategy

Production releases use fixed semantic version tags.

Example:

```text
api-monitoring:1.0.0
```

The `latest` tag is optional and is not used as the only production version identifier.

Candidate images and their reports are retained under:

```text
release/artifacts/
```

Automatic deletion of candidate artifacts and automatic rollback are not part of the current workflow.

**Current release status:** Version `1.0.0` was successfully promoted and its image ID was verified against the candidate. A separate production Smoke Test remains pending.

---

## 14. Development Principles

The project follows these engineering principles:

- Modular application architecture.
- Separation of source code and runtime data.
- Centralized configuration.
- Environment-based secret management.
- Input validation and security controls.
- Atomic persistence operations.
- Automated testing.
- Structured logging and error handling.
- Reproducible dependency installation.
- Non-root container execution.
- Explicit release validation and promotion.

---

## 15. Project Status

### Verified Status

| Area | Status |
|---|---|
| Modular application architecture | Completed |
| API monitoring functionality | Completed |
| Alerting and recovery | Completed |
| Grafana integration | Completed |
| Code review and robustness | Completed |
| Unit test suite | 317 passed |
| Test coverage | 98.95% |
| Ruff validation | Passed |
| Docker production build | Passed |
| Docker integration tests | Passed |
| Docker candidate build | Passed |
| Candidate validation | Passed |
| Production promotion `1.0.0` | Successful |
| GitHub Actions configuration | Updated and locally validated |

### Current Test Results

```text
317 passed
Coverage: 98.95%
Ruff: All checks passed
Docker integration tests: Passed
```

These results represent the latest successful local validation.

### Remaining Development Work

The next development stages include:

- Final Test Suite Reorganization.
- Oracle Cloud development and testing deployment.
- Continuous Monitoring Runtime.
- Security monitoring automation.
- Automated backup.
- Application management interface.
- Historical monitoring dashboard improvements.
- AI-assisted incident analysis.
- Production Smoke Testing.
- Portfolio case study preparation.

The project is being developed incrementally, with emphasis on reliability, security, maintainability, and production-oriented engineering practices.
