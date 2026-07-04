"""Network safety helpers (SSRF protection for the web scraper)."""
import ipaddress
import socket
from urllib.parse import urlparse

from refinedata_mcp import config
from refinedata_mcp.logic.io_utils import ToolError

_ALLOWED_SCHEMES = ("http", "https")


def validate_url(url: str) -> None:
    """Reject non-HTTP(S) URLs and any host that resolves to a non-public IP.

    This blocks SSRF vectors such as cloud metadata endpoints
    (169.254.169.254), loopback, and private/internal ranges. Override with
    REFINEDATA_ALLOW_PRIVATE_URLS=true for trusted local use.
    """
    parsed = urlparse(url)
    if parsed.scheme not in _ALLOWED_SCHEMES:
        raise ToolError(
            f"Blocked URL scheme '{parsed.scheme or '(none)'}'. Only http/https are allowed."
        )
    host = parsed.hostname
    if not host:
        raise ToolError("Invalid URL: missing host.")

    if config.ALLOW_PRIVATE_URLS:
        return

    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    try:
        addrinfo = socket.getaddrinfo(host, port)
    except socket.gaierror as exc:
        raise ToolError(f"Could not resolve host '{host}': {exc}") from exc

    for *_unused, sockaddr in addrinfo:
        ip = ipaddress.ip_address(sockaddr[0])
        if (
            ip.is_private
            or ip.is_loopback
            or ip.is_link_local
            or ip.is_reserved
            or ip.is_multicast
            or ip.is_unspecified
        ):
            raise ToolError(
                f"Blocked request to non-public address {ip} (host '{host}'). "
                "Set REFINEDATA_ALLOW_PRIVATE_URLS=true to override."
            )
