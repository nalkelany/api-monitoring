import hashlib
from urllib.parse import parse_qsl, unquote, urlencode, urlparse


def hash_url(url):
    """Generate a SHA-256 hash for a URL.

    Args:
        url (str): URL to hash.

    Returns:
        str: Hexadecimal SHA-256 hash of the URL.
    """
    return hashlib.sha256(url.encode("utf-8")).hexdigest()


def redact_url(url):
    """Redact sensitive information from a URL.

    Removes credentials, masks sensitive query parameters and path
    values, and replaces URL fragments with a redaction marker.

    Args:
        url (str): URL to sanitize.

    Returns:
        str: URL with sensitive information redacted.
    """

    sensitive_params = {
        "api_key",
        "apikey",
        "key",
        "token",
        "access_token",
        "authorization",
        "password",
        "secret",
        "client_secret",
        "signature",
        "sig",
    }

    parsed_url = urlparse(url)

    # Remove username and password from the network location
    safe_netloc = parsed_url.netloc.rsplit("@", 1)[-1]

    # Redact sensitive query parameters
    query_params = parse_qsl(
        parsed_url.query,
        keep_blank_values=True,
    )

    safe_params = [
        (key, "***" if key.lower() in sensitive_params else value)
        for key, value in query_params
    ]

    safe_query = urlencode(safe_params)

    # Redact the entire fragment
    safe_fragment = "***" if parsed_url.fragment else ""

    path_segments = parsed_url.path.split("/")

    for index, segment in enumerate(path_segments[:-1]):
        if unquote(segment).lower() in sensitive_params:
            path_segments[index + 1] = "***"

    safe_path = "/".join(path_segments)

    return parsed_url._replace(
        netloc=safe_netloc,
        path=safe_path,
        query=safe_query,
        fragment=safe_fragment,
    ).geturl()
