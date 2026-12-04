import os
import requests
from dotenv import load_dotenv
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
ENV_FILE = BASE_DIR / ".env"

load_dotenv(dotenv_path=ENV_FILE)


class TelegramAlertError(Exception):
    """Safe exception for Telegram delivery failures."""


def send_telegram_alert(message):
    BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")
    CHAT_ID = os.getenv("TELEGRAM_CHAT_ID")

    if not BOT_TOKEN or not CHAT_ID:
        raise ValueError("Telegram credentials are missing.")

    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"

    payload = {
        "chat_id": CHAT_ID,
        "text": message,
    }

    try:
        response = requests.post(url, json=payload, timeout=10)

    except requests.exceptions.Timeout:
        raise TelegramAlertError("Telegram request timed out.") from None

    except requests.exceptions.ConnectionError:
        raise TelegramAlertError("Telegram connection failed.") from None

    except requests.exceptions.RequestException:
        raise TelegramAlertError("Telegram HTTP request failed.") from None

    if response.status_code >= 400:
        raise TelegramAlertError(f"Telegram HTTP error: {response.status_code}")

    try:
        result = response.json()
        if not isinstance(result, dict):
            raise TelegramAlertError("Telegram returned an invalid response format.")
    except ValueError:
        raise TelegramAlertError(
            "Telegram returned an invalid JSON response."
        ) from None

    if not result.get("ok"):
        raise TelegramAlertError(
            f"Telegram API error: " f"{result.get('description', 'Unknown error.')}"
        )

    return result


if __name__ == "__main__":
    send_telegram_alert("API Monitoring: Telegram Alert is working!")
    print("Telegram alert sent successfully.")
