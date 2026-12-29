from api_observer.report_generator import generate_report


def test_generate_report():
    results = [
        {
            "url": "https://example.com",
            "status": 200,
            "result": "Healthy",
            "response_time_ms": 100,
        },
        {
            "url": "https://example.com/error",
            "status": 404,
            "result": "HTTP Error",
            "response_time_ms": 200,
        },
        {
            "url": "https://example.com/slow",
            "status": None,
            "result": "Timeout",
            "response_time_ms": 300,
        },
        {
            "url": "https://example.com/slow-api",
            "status": 200,
            "result": "Healthy",
            "response_time_ms": 1500,
        },
    ]

    summary = generate_report(results)

    assert summary == {
        "total": 4,
        "healthy": 2,
        "failed": 2,
        "average_response_time_ms": 525.0,
        "min_response_time_ms": 100,
        "max_response_time_ms": 1500,
        "slow_apis": 1,
        "slow_apis_details": [
            {
                "url": "https://example.com/slow-api",
                "status": 200,
                "result": "Healthy",
                "response_time_ms": 1500,
            }
        ],
    }
    assert len(summary["slow_apis_details"]) == 1

    assert summary["slow_apis_details"][0]["url"] == ("https://example.com/slow-api")

    assert summary["slow_apis_details"][0]["response_time_ms"] == 1500


def test_generate_report_invalid_response_times():
    results = [
        {"result": "Healthy", "response_time_ms": 100},
        {"result": "Healthy", "response_time_ms": None},
        {"result": "Healthy", "response_time_ms": "invalid"},
        {"result": "Healthy", "response_time_ms": True},
        {"result": "Healthy", "response_time_ms": float("nan")},
        {"result": "Healthy", "response_time_ms": float("inf")},
    ]

    report = generate_report(results)

    assert report["total"] == 6
    assert report["healthy"] == 6
    assert report["failed"] == 0
    assert report["average_response_time_ms"] == 100
    assert report["min_response_time_ms"] == 100
    assert report["max_response_time_ms"] == 100
    assert report["slow_apis"] == 0
    assert report["slow_apis_details"] == []


def test_generate_report_incomplete_results():
    results = [
        None,
        "invalid",
        {},
        {"response_time_ms": 200},
    ]

    report = generate_report(results)

    assert report["total"] == 4
    assert report["healthy"] == 0
    assert report["failed"] == 0
    assert report["average_response_time_ms"] == 200
    assert report["min_response_time_ms"] == 200
    assert report["max_response_time_ms"] == 200
    assert report["slow_apis"] == 0
