# API Monitoring & Incident Intelligence

A Python-based API monitoring and incident intelligence application designed to monitor API availability, detect performance degradation, track state transitions, and deliver automated incident notifications.

The project combines API monitoring, security controls, persistent storage, structured logging, and automated testing into a modular application.

## 1. Features

### API Monitoring
- Monitor multiple HTTP API endpoints.
- Measure response times.
- Detect HTTP errors, timeouts, and connection failures.
- Classify API health states.

### Incident Detection
- Track API availability state transitions.
- Detect performance degradation.
- Identify slow API responses.
- Generate alerts when monitored API states change.

### Notifications
- Batch notifications through Telegram.
- Email notifications.
- Notification delivery result tracking.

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

### Observability
- Structured application logging.
- Automatic log rotation.
- Console and file logging.

### Testing and Visualization
- Automated unit and integration tests.
- Test fixtures for HTTPS certificate validation.
- Grafana integration with SQLite.

---

## 2. Project Architecture

The repository separates application source code, runtime data, and local development artifacts.

```text
api-monitoring/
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
│   ├── tests/
│   ├── api_monitor.py
│   └── config.json
│
├── local_data/
│   ├── databases/
│   ├── logs/
│   ├── reports/
│   └── runtime/
│
├── local_environment/
│   ├── .venv/
│   ├── .pytest_cache/
│   ├── .ruff_cache/
│   └── pycache/
│
├── Dockerfile
├── .dockerignore
├── docker/
│   └── tests/
│       ├── Dockerfile.alpine-test
│       └── compose.alpine-test.yaml
├── README.md
├── requirements.txt
├── requirements-dev.txt
├── .gitignore
└── pyproject.toml
```

### Directory Responsibilities

| Directory | Responsibility |
|---|---|
| `project/` | Application source code, tests, configuration, and documentation |
| `local_data/` | Runtime databases, logs, reports, and state files |
| `local_environment/` | Virtual environment and local development caches |

Runtime data and development artifacts are kept separate from application source code.

---

## 3. Technology Stack

| Technology | Purpose |
|---|---|
| Python 3.14.6 | Local development and testing |
| Requests 2.34.2 | HTTP communication |
| urllib3 2.8.0 | HTTP connection handling and secure IP pinning |
| python-dotenv 1.2.4 | Environment configuration |
| SQLite | Persistent monitoring history |
| JSON | Configuration and reports |
| Pytest 9.2.0 | Automated testing |
| Pytest-Cov 7.1.0 | Test coverage |
| Ruff 0.17.6 | Code quality and linting |
| Docker | Containerization |
| Docker Compose | Container orchestration |
| Grafana | Monitoring visualization |

---

## 4. Requirements

- Python 3.14.6 (local development)
- pip
- Git
- Docker and Docker Compose (optional)
- Docker image: Python 3.15.3 Alpine

---

## 5. Installation

### 5.1 Clone the repository

```bash
git clone https://github.com/nalkelany/api-monitoring.git
cd api-monitoring
```

### 5.2 Create a virtual environment

On Windows PowerShell:

```powershell
python -m venv local_environment/.venv
```

Activate the environment:

```powershell
.\local_environment\.venv\Scripts\Activate.ps1
```

### 5.3 Install dependencies

Runtime dependencies:

```powershell
python -m pip install -r requirements.txt
```

Development dependencies:

```powershell
python -m pip install -r requirements-dev.txt
```

---

## 6. Configuration

Application configuration is maintained in:

```text
project/config.json
```

### 6.1 Monitoring Configuration

The configuration file defines:

- API endpoint URLs.
- Request timeout.
- Slow response threshold.
- Security settings.
- Logging settings.

Example:

```json
{
    "urls": [
        "https://jsonplaceholder.typicode.com/users",
        "https://httpbin.org/delay/10"
    ],
    "timeout": 2,
    "slow_response_threshold_ms": 1000,
    "security": {
        "allow_private_networks": false,
        "allowed_private_networks": [],
        "allow_loopback": false,
        "allow_link_local": false,
        "allow_redirects": false
    },
    "logging": {
        "level": "INFO",
        "format": "%(asctime)s | %(levelname)s | %(message)s",
        "date_format": "%Y-%m-%d %H:%M:%S",
        "log_file": "local_data/logs/api_monitor.log",
        "max_bytes": 5242880,
        "backup_count": 5
    }
}
```

**Security note:** Review private-network access settings before monitoring user-controlled or externally supplied URLs.

### 6.2 Environment Variables

Create a `.env` file in the repository root:

```text
api-monitoring/
├── .env
├── project/
└── ...
```

Configure the following variables:

```env
TELEGRAM_BOT_TOKEN=your_telegram_bot_token
TELEGRAM_CHAT_ID=your_telegram_chat_id

YANDEX_EMAIL=your_email_address
YANDEX_APP_PASSWORD=your_application_password
```

Never commit `.env` or expose credentials in source code, logs, or public repositories.

---

## 7. Running the Application

From the repository root, with the virtual environment activated:

```powershell
python project/api_monitor.py
```

The application executes a monitoring cycle:

1. Load and validate configuration.
2. Validate configured API URLs.
3. Check API availability.
4. Measure response times.
5. Detect state transitions.
6. Generate notifications.
7. Persist monitoring states.
8. Generate the monitoring report.

---

## 8. Docker

### 8.1 Docker Configuration

The project uses Docker and Docker Compose for containerized execution.

The main Docker files are located in the repository root:

- `Dockerfile`
- `compose.yaml`
- `.dockerignore`

The Docker image uses Python 3.15.3 Alpine and applies the following security configurations:

- Non-root application user (UID 10001).
- Read-only container filesystem.
- All Linux capabilities dropped.
- `no-new-privileges` security option.
- Persistent runtime storage through `local_data/`.

### 8.2 Running with Docker

A `.env` file must exist in the repository root.

Build and start the application:

```powershell
docker compose up --build
```

The application and database updater run as separate containers. Both complete their execution after processing the monitoring cycle.

### 8.3 Docker Test Environment

Additional Docker test configurations are maintained separately:

```text
docker/
└── tests/
    ├── Dockerfile.alpine-test
    └── compose.alpine-test.yaml
```

Build the test image:

```powershell
docker compose -f docker/tests/compose.alpine-test.yaml build --no-cache
```

Run the test containers:

```powershell
docker compose -f docker/tests/compose.alpine-test.yaml up --force-recreate
```

These configurations are used to validate Docker image builds, container execution, security settings, and persistent storage independently of the main Docker configuration.

---

## 9. Runtime Data

Runtime files are stored outside the source directory.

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

The project uses Pytest for automated testing.

Run the complete test suite:

```powershell
pytest project/tests -q
```

Run a specific test module:

```powershell
pytest project/tests/test_api_checker.py -q
```

Run tests with coverage:

```powershell
coverage run -m pytest project/tests -q
```

Generate a coverage report:

```powershell
coverage report
```

The project currently has **306 passing automated tests**.

---

## 12. Code Quality

Ruff is used for Python linting.

Run:

```powershell
ruff check project
```

The Ruff cache is stored under:

```text
local_environment/.ruff_cache/
```

Pytest cache and Python bytecode are also redirected to `local_environment/`.

---

## 13. Development Principles

The project follows these principles:

- Modular application architecture.
- Separation of source code and runtime data.
- Centralized configuration.
- Environment-based secret management.
- Input validation and security controls.
- Atomic persistence operations.
- Automated testing.
- Structured logging and error handling.

---

## 14. Project Status

The project is being developed incrementally, with emphasis on reliability, security, maintainability, and production-oriented application support practices.

Current verified status:

- 306 automated tests passing.
- Modular application structure.
- Centralized configuration.
- Runtime data separation.
- Logging and notification systems.
- SQLite persistence.
- Security utilities and SSRF protection.
- Grafana integration configuration.

Further development includes security monitoring automation, documentation improvements, automated backup, application management interfaces, historical dashboards, and AI-assisted incident analysis.
