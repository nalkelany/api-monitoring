from unittest.mock import patch

from api_monitor import process_alerts


def test_process_alerts_success():
    alerts = [{"alert_type": "API RECOVERED"}]
    api_states = {"https://example.com": "Healthy"}
    performance_states = {"https://example.com": "Normal"}

    with (
        patch(
            "api_monitor.create_and_send_batch_alert",
            return_value={
                "telegram": "success",
                "email": "failed",
            },
        ),
        patch("api_monitor.save_api_states") as mock_save_api,
        patch("api_monitor.save_performance_states") as mock_save_performance,
    ):
        process_alerts(alerts, api_states, performance_states)

    mock_save_api.assert_called_once_with(api_states)
    mock_save_performance.assert_called_once_with(performance_states)


def test_process_alerts_all_channels_failed():
    alerts = [{"alert_type": "API RECOVERED"}]
    api_states = {"https://example.com": "Healthy"}
    performance_states = {"https://example.com": "Normal"}

    with (
        patch(
            "api_monitor.create_and_send_batch_alert",
            return_value={
                "telegram": "failed: connection error",
                "email": "failed: authentication error",
            },
        ),
        patch("api_monitor.save_api_states") as mock_save_api,
        patch("api_monitor.save_performance_states") as mock_save_performance,
    ):
        process_alerts(alerts, api_states, performance_states)

    mock_save_api.assert_not_called()
    mock_save_performance.assert_not_called()


def test_process_alerts_no_alerts():
    alerts = []
    api_states = {"https://example.com": "Healthy"}
    performance_states = {"https://example.com": "Normal"}

    with (
        patch("api_monitor.save_api_states") as mock_save_api,
        patch("api_monitor.save_performance_states") as mock_save_performance,
        patch("api_monitor.create_and_send_batch_alert") as mock_send_alert,
    ):
        process_alerts(alerts, api_states, performance_states)

    mock_save_api.assert_called_once_with(api_states)
    mock_save_performance.assert_called_once_with(performance_states)
    mock_send_alert.assert_not_called()
