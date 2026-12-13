from app_configuration.config_validator import is_valid_number


def generate_report(results, slow_response_threshold_ms=1000):
    """Generate a monitoring summary from API check results.

    Args:
        results (list): API monitoring results.
        slow_response_threshold_ms (int): Threshold in milliseconds
            for classifying slow APIs.

    Returns:
        dict: Summary containing health counts, response-time statistics,
            and details of slow APIs.
    """

    response_times = [
        result["response_time_ms"]
        for result in results
        if isinstance(result, dict) and is_valid_number(result.get("response_time_ms"))
    ]

    slow_apis = [
        result
        for result in results
        if isinstance(result, dict)
        and is_valid_number(result.get("response_time_ms"))
        and result["response_time_ms"] >= slow_response_threshold_ms
    ]

    average_response_time = (
        round(sum(response_times) / len(response_times), 2) if response_times else 0
    )

    min_response_time = round(min(response_times), 2) if response_times else 0
    max_response_time = round(max(response_times), 2) if response_times else 0

    report = {
        "total": len(results),
        "healthy": 0,
        "failed": 0,
        "average_response_time_ms": average_response_time,
        "min_response_time_ms": min_response_time,
        "max_response_time_ms": max_response_time,
        "slow_apis": len(slow_apis),
        "slow_apis_details": slow_apis,
    }

    for result in results:
        if not isinstance(result, dict):
            continue

        if result.get("result") == "Healthy":
            report["healthy"] += 1

        elif "result" in result:
            report["failed"] += 1

    return report
