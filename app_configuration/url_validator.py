from urllib.parse import urlparse


def is_valid_url(url):
    if not isinstance(url, str) or not url:
        return False

    if any(char.isspace() for char in url):
        return False

    try:
        parsed_url = urlparse(url)

        return (
            parsed_url.scheme in ("http", "https")
            and bool(parsed_url.hostname)
            and (parsed_url.port is None or 1 <= parsed_url.port <= 65535)
        )

    except ValueError:
        return False
