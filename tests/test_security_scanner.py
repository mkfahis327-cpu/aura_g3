import socket

import pytest
from fastapi import HTTPException

from backend.app.security_scanner.router import WebsiteScanRequest, _resolve_public_host


def test_scan_url_adds_https_scheme():
    request = WebsiteScanRequest(url="example.com")
    assert request.url == "https://example.com/"


@pytest.mark.parametrize("url", [
    "ftp://example.com",
    "http://user:password@example.com",
    "http://example.com:8080",
])
def test_scan_rejects_unsupported_urls(url):
    with pytest.raises(ValueError):
        WebsiteScanRequest(url=url)


def test_scan_blocks_loopback_ip():
    with pytest.raises(HTTPException) as error:
        _resolve_public_host("127.0.0.1")
    assert error.value.status_code == 400


def test_scan_blocks_private_dns_results(monkeypatch):
    monkeypatch.setattr(
        socket,
        "getaddrinfo",
        lambda *args, **kwargs: [
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("10.0.0.5", 0))
        ],
    )
    with pytest.raises(HTTPException) as error:
        _resolve_public_host("internal.example")
    assert error.value.status_code == 400


def test_scan_accepts_public_dns_results(monkeypatch):
    monkeypatch.setattr(
        socket,
        "getaddrinfo",
        lambda *args, **kwargs: [
            (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 0))
        ],
    )
    assert _resolve_public_host("example.com") == ["93.184.216.34"]
