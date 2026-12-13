# API Monitoring & Incident Intelligence

## Overview

A Python-based API monitoring application that checks multiple API endpoints, measures response times, detects failures and state changes, generates monitoring reports, and sends alerts through email and Telegram.

The application also stores monitoring data in JSON files and SQLite, providing a foundation for historical analysis and visualization through Grafana.

## Features

- **API Monitoring:** Checks multiple API endpoints using HTTP requests.
- **Configuration Validation:** Validates configuration structure, required values, and URL formats.
- **Error Classification:** Identifies HTTP errors, timeouts, connection failures, and other request-related errors.
- **Response Time Monitoring:** Measures API response times and identifies slow responses.
- **State Management:** Tracks API health states and detects state transitions.
- **Performance Tracking:** Monitors changes in API response performance.
- **Alerting:** Sends batch notifications through email and Telegram.
- **Reporting:** Generates JSON reports containing monitoring results, summaries, and UTC timestamps.
- **Data Persistence:** Stores monitoring states and results in JSON files and SQLite.
- **Security:** Redacts sensitive URL information in logs and supports URL hashing.
- **Logging:** Provides structured logging with log rotation.
- **Testing:** Includes automated unit and integration tests.
- **Containerization:** Supports Docker and Docker Compose.
- **Visualization:** Supports Grafana integration using an SQLite data source.

## Project Structure

```text
api-monitoring/
│
├── .github/
│   └── workflows/
│       └── run-tests.yml
│
├── api_observer/
│   ├── api_checker.py
│   ├── report_generator.py
│   └── response_time.py
│
├── app_configuration/
│   ├── config_loader.py
│   ├── config_validator.py
│   └── url_validator.py
│
├── data/
│   └── .gitkeep
│
├── data_persistence/
│   ├── database_updater.py
│   └── json_storage.py
│
├── grafana/
│   └── docker-compose.yaml
│
├── log/
│
├── notification_engine/
│   ├── alert_manager.py
│   ├── email_alert.py
│   └── telegram_alert.py
│
├── runtime_state/
│   ├── state_manager.py
│   └── state_transitions.py
│
├── security_utilities/
│   └── url_security.py
│
├── system_observability/
│   └── logging_setup.py
│
├── tests/
│
├── api_monitor.py
├── compose.yaml
├── config.json
├── Dockerfile
├── requirements.txt
├── requirements-dev.txt
├── .dockerignore
├── .gitignore
└── README.md
```

Generated reports, state files, database files, and logs are stored in `data/` and `log/` and are excluded from version control.

## Requirements

- Python 3.14
- pip
- Docker and Docker Compose (optional)
- Git

## Installation

### 1. Clone the repository

```bash
git clone https://github.com/nalkelany/api-monitoring.git
cd api-monitoring
```

### 2. Create a virtual environment

```bash
python -m venv .venv
```

Activate it on Windows PowerShell:

```powershell
.\.venv\Scripts\Activate.ps1
```

### 3. Install dependencies

For application runtime:

```bash
python -m pip install -r requirements.txt
```

For development and testing:

```bash
python -m pip install -r requirements-dev.txt
```

## Configuration

### API Monitoring Configuration

Edit `config.json` to configure API endpoints and monitoring parameters.

Example:

```json
{
    "urls": [
        "https://jsonplaceholder.typicode.com/users",
        "https://httpbin.org/delay/10"
    ],
    "timeout": 2,
    "slow_response_threshold_ms": 1000,
    "logging": {
        "level": "INFO",
        "format": "%(asctime)s | %(levelname)s | %(message)s",
        "date_format": "%Y-%m-%d %H:%M:%S",
        "log_file": "log/api_monitor.log",
        "max_bytes": 5242880,
        "backup_count": 5
    }
}
```

### Environment Variables

Create a `.env` file in the project root for notification credentials.

Configure the required values for:

- Telegram bot token and chat ID.
- Email account and application password.

**Security
