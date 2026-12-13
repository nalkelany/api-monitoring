from runtime_state.state_transitions import process_state_transition


def test_first_healthy_response_generates_no_alert():
    api_states = {}
    performance_states = {}

    alerts = process_state_transition(
        "https://example.com",
        {"result": "Healthy", "response_time_ms": 200},
        api_states,
        performance_states,
        1000,
    )

    assert alerts == []
    assert list(api_states.values()) == ["Healthy"]
    assert list(performance_states.values()) == ["Normal"]


def test_api_down_generates_alert():
    alerts = process_state_transition(
        "https://example.com",
        {"result": "Timeout", "response_time_ms": 5000},
        {},
        {},
        1000,
    )

    assert len(alerts) == 1
    assert alerts[0]["alert_type"] == "API DOWN"


def test_api_recovery_generates_alert():
    url = "https://example.com"
    api_states = {}
    performance_states = {}

    process_state_transition(
        url,
        {"result": "Timeout", "response_time_ms": 5000},
        api_states,
        performance_states,
        1000,
    )

    alerts = process_state_transition(
        url,
        {"result": "Healthy", "response_time_ms": 200},
        api_states,
        performance_states,
        1000,
    )

    assert len(alerts) == 1
    assert alerts[0]["alert_type"] == "API RECOVERED"


def test_slow_response_generates_alert():
    alerts = process_state_transition(
        "https://example.com",
        {"result": "Healthy", "response_time_ms": 1500},
        {},
        {},
        1000,
    )

    assert len(alerts) == 1
    assert alerts[0]["alert_type"] == "SLOW RESPONSE"


def test_response_time_recovery_generates_alert():
    url = "https://example.com"
    api_states = {}
    performance_states = {}

    process_state_transition(
        url,
        {"result": "Healthy", "response_time_ms": 1500},
        api_states,
        performance_states,
        1000,
    )

    alerts = process_state_transition(
        url,
        {"result": "Healthy", "response_time_ms": 200},
        api_states,
        performance_states,
        1000,
    )

    assert len(alerts) == 1
    assert alerts[0]["alert_type"] == "RESPONSE TIME RECOVERED"
