import ssl
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import Mock, patch

import pytest
import requests
from security_utilities.secure_http import (
    PinnedHTTPSConnection,
    SecureHTTPAdapter,
    SecureSession,
    create_secure_session,
)


def test_secure_session_uses_configured_redirect_policy():
    config = {"allow_redirects": False}
    session = SecureSession(config)

    with patch("requests.Session.request") as mocked:
        session.request("GET", "http://example.com")

    assert mocked.call_args.kwargs["allow_redirects"] is False

    session.close()


def test_secure_session_revalidates_redirect_destination(monkeypatch):
    class RedirectHandler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path == "/start":
                self.send_response(302)
                self.send_header(
                    "Location",
                    f"http://127.0.0.1:{self.server.server_port}/final",
                )
                self.end_headers()
            else:
                self.send_response(200)
                self.end_headers()

        def log_message(self, format, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), RedirectHandler)
    thread = threading.Thread(target=server.serve_forever)
    thread.start()

    validation_calls = []

    def mock_validation(url, security_config):
        validation_calls.append(url)
        return ["127.0.0.1"]

    monkeypatch.setattr(
        "security_utilities.secure_http.validate_url_destination",
        mock_validation,
    )

    session = SecureSession({"allow_redirects": True})

    try:
        response = session.get(
            f"http://localhost:{server.server_port}/start",
            timeout=3,
        )

        assert response.status_code == 200
        assert len(validation_calls) == 2
        assert "localhost" in validation_calls[0]
        assert "127.0.0.1" in validation_calls[1]

    finally:
        session.close()
        server.shutdown()
        server.server_close()
        thread.join()


def test_secure_session_blocks_untrusted_redirect(monkeypatch):
    class RedirectHandler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(302)
            self.send_header(
                "Location",
                "http://blocked.example/final",
            )
            self.end_headers()

        def log_message(self, format, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), RedirectHandler)
    thread = threading.Thread(target=server.serve_forever)
    thread.start()

    validation_calls = []

    def mock_validation(url, security_config):
        validation_calls.append(url)

        if "blocked.example" in url:
            raise ValueError("Destination IP is not trusted.")

        return ["127.0.0.1"]

    monkeypatch.setattr(
        "security_utilities.secure_http.validate_url_destination",
        mock_validation,
    )

    session = SecureSession({"allow_redirects": True})

    try:
        with pytest.raises(ValueError, match="Destination IP is not trusted"):
            session.get(
                f"http://localhost:{server.server_port}/start",
                timeout=3,
            )

        assert len(validation_calls) == 2
    finally:
        session.close()
        server.shutdown()
        server.server_close()
        thread.join()


def test_secure_session_does_not_follow_redirect_when_disabled(monkeypatch):
    class RedirectHandler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(302)
            self.send_header(
                "Location",
                f"http://localhost:{self.server.server_port}/final",
            )
            self.end_headers()

        def log_message(self, format, *args):
            pass

    server = ThreadingHTTPServer(("127.0.0.1", 0), RedirectHandler)
    thread = threading.Thread(target=server.serve_forever)
    thread.start()

    validation_calls = []

    def mock_validation(url, security_config):
        validation_calls.append(url)
        return ["127.0.0.1"]

    monkeypatch.setattr(
        "security_utilities.secure_http.validate_url_destination",
        mock_validation,
    )

    session = SecureSession({"allow_redirects": False})

    try:
        response = session.get(
            f"http://localhost:{server.server_port}/start",
            timeout=3,
        )

        assert response.status_code == 302
        assert len(validation_calls) == 1
        assert response.url.endswith("/start")
    finally:
        session.close()
        server.shutdown()
        server.server_close()
        thread.join()


def test_secure_http_adapter_blocks_explicit_proxy():
    adapter = SecureHTTPAdapter(
        {
            "allow_redirects": False,
            "allowed_private_networks": [],
            "allow_private_networks": False,
            "allow_loopback": False,
            "allow_link_local": False,
        }
    )

    request = requests.Request(
        "GET",
        "http://example.com",
    ).prepare()

    with pytest.raises(ValueError, match="Proxies are not allowed"):
        adapter.send(
            request,
            proxies={"http": "http://proxy.example:8080"},
        )

    adapter.close()


def test_connection_pool_is_separated_by_pinned_ip():
    adapter = SecureHTTPAdapter(
        {
            "allow_redirects": False,
            "allowed_private_networks": [],
            "allow_private_networks": False,
            "allow_loopback": False,
            "allow_link_local": False,
        }
    )

    pool_1 = adapter.poolmanager.connection_from_host(
        "example.com",
        port=80,
        scheme="http",
        pool_kwargs={"pinned_ip": "93.184.216.34"},
    )

    pool_2 = adapter.poolmanager.connection_from_host(
        "example.com",
        port=80,
        scheme="http",
        pool_kwargs={"pinned_ip": "1.1.1.1"},
    )

    try:
        assert pool_1 is not pool_2
        assert pool_1.conn_kw["pinned_ip"] == "93.184.216.34"
        assert pool_2.conn_kw["pinned_ip"] == "1.1.1.1"
    finally:
        adapter.close()


def test_secure_session_close_releases_connection_pools():
    session = SecureSession(
        {
            "allow_redirects": False,
            "allowed_private_networks": [],
            "allow_private_networks": False,
            "allow_loopback": False,
            "allow_link_local": False,
        }
    )

    adapter = session.get_adapter("http://example.com")

    adapter.poolmanager.connection_from_host(
        "example.com",
        port=80,
        scheme="http",
        pool_kwargs={"pinned_ip": "93.184.216.34"},
    )

    assert len(adapter.poolmanager.pools) > 0

    session.close()

    assert len(adapter.poolmanager.pools) == 0


def test_create_secure_session_returns_configured_session():
    config = {"allow_redirects": False}

    session = create_secure_session(config)

    try:
        assert isinstance(session, SecureSession)
        assert session.security_config is config
        assert session.trust_env is False
    finally:
        session.close()


def test_pinned_https_connection_stores_pinned_ip():
    connection = PinnedHTTPSConnection(
        "example.com",
        pinned_ip="93.184.216.34",
    )

    try:
        assert connection.pinned_ip == "93.184.216.34"
        assert connection.host == "example.com"
    finally:
        connection.close()


def test_pinned_https_connection_uses_pinned_ip(monkeypatch):
    expected_socket = Mock()
    captured_args = {}

    def mock_create_connection(address, timeout, **kwargs):
        captured_args["address"] = address
        captured_args["timeout"] = timeout
        captured_args.update(kwargs)
        return expected_socket

    monkeypatch.setattr(
        "security_utilities.secure_http.create_connection",
        mock_create_connection,
    )

    connection = PinnedHTTPSConnection(
        "example.com",
        port=443,
        pinned_ip="93.184.216.34",
    )

    try:
        result = connection._new_conn()

        assert result is expected_socket
        assert captured_args["address"] == ("93.184.216.34", 443)
        assert captured_args["timeout"] == connection.timeout
        assert captured_args["source_address"] == connection.source_address
        assert captured_args["socket_options"] == connection.socket_options
    finally:
        connection.close()


def test_pinned_https_connection_preserves_tls_hostname_and_verification(
    monkeypatch,
):
    captured_args = {}
    expected_socket = Mock()

    def mock_ssl_wrap(**kwargs):
        captured_args.update(kwargs)
        return expected_socket, True

    connection = PinnedHTTPSConnection(
        "example.com",
        port=443,
        pinned_ip="93.184.216.34",
    )

    monkeypatch.setattr(
        connection,
        "_new_conn",
        lambda: object(),
    )

    monkeypatch.setattr(
        "urllib3.connection._ssl_wrap_socket_and_match_hostname",
        mock_ssl_wrap,
    )

    try:
        connection.connect()

        assert captured_args["server_hostname"] == "example.com"
        assert captured_args["cert_reqs"] == ssl.CERT_REQUIRED
        assert connection.sock is expected_socket
        assert connection.is_verified is True
    finally:
        connection.close()


def test_secure_session_uses_pinned_ip_and_verifies_tls(monkeypatch):
    observed_sni = []

    class HTTPSHandler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"HTTPS OK")

        def log_message(self, format, *args):
            pass

    cert_dir = Path(__file__).parent / "fixtures" / "certificates"
    cert_file = cert_dir / "server.crt"
    key_file = cert_dir / "server.key"

    server = ThreadingHTTPServer(
        ("127.0.0.1", 0),
        HTTPSHandler,
    )

    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(certfile=cert_file, keyfile=key_file)

    context.set_servername_callback(
        lambda sock, server_name, ctx: observed_sni.append(server_name)
    )

    server.socket = context.wrap_socket(
        server.socket,
        server_side=True,
    )

    thread = threading.Thread(target=server.serve_forever)
    thread.start()

    monkeypatch.setattr(
        "security_utilities.secure_http.validate_url_destination",
        lambda url, config: ["127.0.0.1"],
    )

    session = SecureSession({"allow_redirects": False})

    try:
        response = session.get(
            f"https://example.test:{server.server_port}/",
            verify=str(cert_file),
            timeout=3,
        )

        assert response.status_code == 200
        assert response.content == b"HTTPS OK"
        assert observed_sni == ["example.test"]

    finally:
        session.close()
        server.shutdown()
        server.server_close()
        thread.join()


def test_secure_session_rejects_untrusted_certificate(monkeypatch):
    class HTTPSHandler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"HTTPS OK")

        def log_message(self, format, *args):
            pass

    cert_dir = Path(__file__).parent / "fixtures" / "certificates"
    cert_file = cert_dir / "server.crt"
    key_file = cert_dir / "server.key"

    server = ThreadingHTTPServer(("127.0.0.1", 0), HTTPSHandler)

    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(certfile=cert_file, keyfile=key_file)

    server.socket = context.wrap_socket(
        server.socket,
        server_side=True,
    )

    thread = threading.Thread(target=server.serve_forever)
    thread.start()

    monkeypatch.setattr(
        "security_utilities.secure_http.validate_url_destination",
        lambda url, config: ["127.0.0.1"],
    )

    session = SecureSession({"allow_redirects": False})

    try:
        with pytest.raises(requests.exceptions.SSLError):
            session.get(
                f"https://example.test:{server.server_port}/",
                verify=True,
                timeout=3,
            )

    finally:
        session.close()
        server.shutdown()
        server.server_close()
        thread.join()


def test_secure_session_rejects_hostname_mismatch(monkeypatch):
    cert_dir = Path(__file__).parent / "fixtures" / "certificates"
    cert_file = cert_dir / "server.crt"
    key_file = cert_dir / "server.key"

    server = ThreadingHTTPServer(("127.0.0.1", 0), BaseHTTPRequestHandler)

    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(certfile=cert_file, keyfile=key_file)

    server.socket = context.wrap_socket(
        server.socket,
        server_side=True,
    )

    thread = threading.Thread(target=server.serve_forever)
    thread.start()

    monkeypatch.setattr(
        "security_utilities.secure_http.validate_url_destination",
        lambda url, config: ["127.0.0.1"],
    )

    session = SecureSession({"allow_redirects": False})

    try:
        with pytest.raises(requests.exceptions.SSLError):
            session.get(
                f"https://wrong.example.test:{server.server_port}/",
                verify=str(cert_file),
                timeout=3,
            )

    finally:
        session.close()
        server.shutdown()
        server.server_close()
        thread.join()


@pytest.mark.parametrize("verify", [False, 0])
def test_secure_session_rejects_falsey_tls_verification(
    monkeypatch,
    verify,
):
    monkeypatch.setattr(
        "security_utilities.secure_http.validate_url_destination",
        lambda url, config: ["127.0.0.1"],
    )

    session = SecureSession({"allow_redirects": False})

    try:
        with pytest.raises(
            ValueError,
            match="TLS certificate verification cannot be disabled",
        ):
            session.get(
                "https://127.0.0.1",
                verify=verify,
            )
    finally:
        session.close()
