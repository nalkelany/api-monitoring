from functools import partial

import requests
from requests.adapters import HTTPAdapter
from urllib3 import HTTPConnectionPool, HTTPSConnectionPool, PoolManager
from urllib3.connection import HTTPConnection, HTTPSConnection
from urllib3.poolmanager import PoolKey, _default_key_normalizer
from urllib3.util.connection import create_connection

from security_utilities.ssrf_protection import validate_url_destination


class PinnedHTTPConnection(HTTPConnection):
    """HTTP connection pinned to a previously validated IP address."""

    def __init__(self, *args, pinned_ip, **kwargs):
        """Initialize an HTTP connection using a validated destination IP."""

        self.pinned_ip = pinned_ip
        super().__init__(*args, **kwargs)

    def _new_conn(self):
        """Create a TCP connection directly to the pinned IP address."""

        return create_connection(
            (self.pinned_ip, self.port),
            self.timeout,
            source_address=self.source_address,
            socket_options=self.socket_options,
        )


class PinnedHTTPSConnection(HTTPSConnection):
    """HTTPS connection pinned to a validated IP while preserving TLS hostname."""

    def __init__(self, *args, pinned_ip, **kwargs):
        """Initialize an HTTPS connection using a validated destination IP."""

        self.pinned_ip = pinned_ip
        super().__init__(*args, **kwargs)

    def _new_conn(self):
        """Create a TCP connection directly to the pinned IP address."""

        return create_connection(
            (self.pinned_ip, self.port),
            self.timeout,
            source_address=self.source_address,
            socket_options=self.socket_options,
        )


class PinnedHTTPConnectionPool(HTTPConnectionPool):
    ConnectionCls = PinnedHTTPConnection


class PinnedHTTPSConnectionPool(HTTPSConnectionPool):
    ConnectionCls = PinnedHTTPSConnection


def pinned_key_normalizer(key_class, request_context):
    """Generate a connection pool key that includes the pinned destination IP."""

    context = request_context.copy()
    pinned_ip = context.pop("pinned_ip")

    context["host"] = f"{context['host']}|{pinned_ip}"

    return _default_key_normalizer(key_class, context)


class PinnedPoolManager(PoolManager):
    """Initialize a pool manager using pinned HTTP and HTTPS connection pools."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        self.pool_classes_by_scheme = {
            "http": PinnedHTTPConnectionPool,
            "https": PinnedHTTPSConnectionPool,
        }

        self.key_fn_by_scheme = {
            scheme: partial(pinned_key_normalizer, PoolKey)
            for scheme in ("http", "https")
        }


class SecureHTTPAdapter(HTTPAdapter):
    def __init__(self, security_config, **kwargs):
        """Initialize the HTTP adapter with the active security configuration."""

        self.security_config = security_config
        super().__init__(**kwargs)

    def build_connection_pool_key_attributes(self, request, verify, cert=None):
        """Build connection pool attributes after validating the destination IP."""

        validated_ips = validate_url_destination(
            request.url,
            self.security_config,
        )

        host_params, pool_kwargs = super().build_connection_pool_key_attributes(
            request,
            verify,
            cert,
        )

        pool_kwargs["pinned_ip"] = validated_ips[0]

        return host_params, pool_kwargs

    def init_poolmanager(self, connections, maxsize, block=False, **pool_kwargs):
        """Initialize the custom pool manager for pinned HTTP connections."""

        self._pool_connections = connections
        self._pool_maxsize = maxsize
        self._pool_block = block

        self.poolmanager = PinnedPoolManager(
            num_pools=connections,
            maxsize=maxsize,
            block=block,
            **pool_kwargs,
        )

    def send(self, request, **kwargs):
        """Send an HTTP request while enforcing destination validation and proxy restrictions."""

        verify = kwargs.get("verify", True)

        if verify is not True and not (isinstance(verify, str) and verify):
            raise ValueError("TLS certificate verification cannot be disabled.")

        if kwargs.get("proxies"):
            raise ValueError("Proxies are not allowed.")

        return super().send(request, **kwargs)


def create_secure_session(security_config):
    """Create a Requests session using the configured security policy."""

    return SecureSession(security_config)


class SecureSession(requests.Session):
    """Requests session that enforces the configured redirect policy."""

    def __init__(self, security_config):
        super().__init__()

        self.security_config = security_config
        self.trust_env = False

        adapter = SecureHTTPAdapter(security_config)
        self.mount("http://", adapter)
        self.mount("https://", adapter)

    def request(self, method, url, **kwargs):
        """Send requests using the configured redirect policy."""

        kwargs["allow_redirects"] = self.security_config.get(
            "allow_redirects",
            False,
        )

        return super().request(method, url, **kwargs)
