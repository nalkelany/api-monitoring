from security_utilities.url_security import hash_url, redact_url


def process_state_transition(
    url,
    result,
    api_states,
    performance_states,
    slow_response_threshold_ms,
):
    alerts = []

    url_key = hash_url(url)
    previous_state = api_states.get(url_key)
    current_state = result["result"]

    current_performance = (
        "Slow" if result["response_time_ms"] >= slow_response_threshold_ms else "Normal"
    )

    previous_performance = performance_states.get(url_key)

    if current_state == "Healthy":

        if current_performance == "Slow" and previous_performance != "Slow":
            alerts.append(
                {
                    "alert_type": "SLOW RESPONSE",
                    "url": redact_url(url),
                    "status": current_state,
                    "response_time_ms": result["response_time_ms"],
                }
            )

        elif current_performance == "Normal" and previous_performance == "Slow":
            alerts.append(
                {
                    "alert_type": "RESPONSE TIME RECOVERED",
                    "url": redact_url(url),
                    "status": current_state,
                    "response_time_ms": result["response_time_ms"],
                }
            )

        performance_states[url_key] = current_performance

    else:
        performance_states.pop(url_key, None)

    if previous_state is None or previous_state == "Healthy":

        if current_state != "Healthy":
            alerts.append(
                {
                    "alert_type": "API DOWN",
                    "url": redact_url(url),
                    "status": current_state,
                    "response_time_ms": result["response_time_ms"],
                }
            )

    elif previous_state != "Healthy" and current_state == "Healthy":
        alerts.append(
            {
                "alert_type": "API RECOVERED",
                "url": redact_url(url),
                "status": current_state,
                "response_time_ms": result["response_time_ms"],
            }
        )

    api_states[url_key] = current_state

    return alerts
