import pytest

from refinedata_mcp import config
from refinedata_mcp.logic.io_utils import ToolError
from refinedata_mcp.logic.net_utils import validate_url


@pytest.mark.parametrize(
    "url",
    [
        "http://169.254.169.254/latest/meta-data/",  # cloud metadata
        "http://127.0.0.1:8080",                      # loopback
        "http://localhost/admin",                     # loopback by name
        "http://[::1]/",                              # ipv6 loopback
        "http://10.0.0.5/internal",                   # private
    ],
)
def test_blocks_private_and_internal(url):
    with pytest.raises(ToolError):
        validate_url(url)


@pytest.mark.parametrize("url", ["ftp://example.com", "file:///etc/passwd", "gopher://x"])
def test_blocks_non_http_schemes(url):
    with pytest.raises(ToolError):
        validate_url(url)


def test_allows_public_url():
    validate_url("https://example.com")  # no raise


def test_override_allows_private(monkeypatch):
    monkeypatch.setattr(config, "ALLOW_PRIVATE_URLS", True)
    validate_url("http://127.0.0.1:8080")  # no raise when override is on
