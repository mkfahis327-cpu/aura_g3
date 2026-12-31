"""Passive, low-impact website security checks for AURA Secure.

Only performs one normal HTTP(S) GET plus a TLS handshake. It does not probe
ports, exploit vulnerabilities, crawl paths, or execute remote content.
"""
import ipaddress
import json
import socket
import ssl
from datetime import datetime, timezone
from urllib.parse import urlsplit, urlunsplit

import httpx
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, field_validator

from backend.app.db.database import get_connection

router = APIRouter(prefix="/api/security", tags=["AURA Secure"])
SECURITY_HEADERS = {
    "strict-transport-security": ("High", "Enable HSTS after confirming HTTPS works across the site."),
    "content-security-policy": ("Medium", "Add a Content-Security-Policy suited to the application's resources."),
    "x-content-type-options": ("Low", "Set X-Content-Type-Options: nosniff."),
    "referrer-policy": ("Low", "Set a restrictive Referrer-Policy such as strict-origin-when-cross-origin."),
    "permissions-policy": ("Low", "Restrict browser features that the application does not need."),
}


class WebsiteScanRequest(BaseModel):
    url: str = Field(min_length=4, max_length=2048)

    @field_validator("url")
    @classmethod
    def validate_url(cls, value: str) -> str:
        value = value.strip()
        parsed = urlsplit(value if "://" in value else f"https://{value}")
        if parsed.scheme not in {"http", "https"}:
            raise ValueError("Only HTTP and HTTPS URLs are supported.")
        if not parsed.hostname or parsed.username or parsed.password:
            raise ValueError("Enter a valid public website URL without credentials.")
        if parsed.port not in {None, 80, 443}:
            raise ValueError("Only standard web ports 80 and 443 are supported.")
        if parsed.scheme == "https" and parsed.port == 80:
            raise ValueError("HTTPS must use port 443.")
        return urlunsplit((parsed.scheme, parsed.netloc, parsed.path or "/", parsed.query, ""))


def _resolve_public_host(host: str) -> list[str]:
    try:
        literal = ipaddress.ip_address(host)
        addresses = [literal]
    except ValueError:
        try:
            records = socket.getaddrinfo(host, None, type=socket.SOCK_STREAM)
            addresses = list({ipaddress.ip_address(item[4][0]) for item in records})
        except socket.gaierror as exc:
            raise HTTPException(400, "The website hostname could not be resolved.") from exc
    if not addresses or any(not address.is_global for address in addresses):
        raise HTTPException(400, "Private, local, and non-public network targets are blocked.")
    return sorted(str(address) for address in addresses)


def _tls_check(host: str) -> dict:
    context = ssl.create_default_context()
    try:
        with socket.create_connection((host, 443), timeout=5) as raw:
            with context.wrap_socket(raw, server_hostname=host) as secured:
                cert = secured.getpeercert()
                expiry = datetime.strptime(cert["notAfter"], "%b %d %H:%M:%S %Y %Z").replace(tzinfo=timezone.utc)
                days = (expiry - datetime.now(timezone.utc)).days
                return {"passed": days >= 0, "severity": "Info" if days >= 14 else "High",
                        "message": f"TLS certificate is valid; expires in {days} days.",
                        "expires_at": expiry.isoformat()}
    except Exception as exc:
        return {"passed": False, "severity": "High", "message": f"TLS validation failed: {type(exc).__name__}."}


def _finding(check: str, severity: str, message: str, recommendation: str) -> dict:
    return {"check": check, "severity": severity, "message": message, "recommendation": recommendation}


def initialize_security_scanner() -> None:
    with get_connection() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS security_scans (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                target TEXT NOT NULL,
                score INTEGER NOT NULL,
                result_json TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            )
        """)


@router.post("/scan")
async def scan_website(body: WebsiteScanRequest):
    parsed = urlsplit(body.url)
    host = parsed.hostname or ""
    addresses = _resolve_public_host(host)
    findings: list[dict] = []
    checks: list[dict] = []

    if parsed.scheme == "https":
        tls = await __import__("asyncio").to_thread(_tls_check, host)
        checks.append({"name": "TLS certificate", **tls})
        if not tls["passed"]:
            findings.append(_finding("TLS certificate", "High", tls["message"], "Install a valid certificate and verify the full certificate chain."))
    else:
        checks.append({"name": "HTTPS", "passed": False, "severity": "High", "message": "The supplied URL uses unencrypted HTTP."})
        findings.append(_finding("HTTPS", "High", "The supplied URL uses unencrypted HTTP.", "Enable HTTPS and redirect HTTP traffic to HTTPS."))

    try:
        timeout = httpx.Timeout(8.0, connect=5.0)
        async with httpx.AsyncClient(timeout=timeout, follow_redirects=False, verify=True,
                                     headers={"User-Agent": "AURA-Secure/1.0 (passive security assessment)"}) as client:
            response = await client.get(body.url)
    except httpx.TimeoutException as exc:
        raise HTTPException(504, "The website did not respond within the scan time limit.") from exc
    except httpx.HTTPError as exc:
        raise HTTPException(502, f"Could not safely retrieve the website: {type(exc).__name__}.") from exc

    headers = {key.lower(): value for key, value in response.headers.items()}
    for header, (severity, recommendation) in SECURITY_HEADERS.items():
        if header in headers:
            checks.append({"name": header, "passed": True, "severity": "Info", "message": "Header is present."})
        else:
            checks.append({"name": header, "passed": False, "severity": severity, "message": "Header is missing."})
            findings.append(_finding(header, severity, f"Missing response header: {header}.", recommendation))

    if response.status_code >= 500:
        findings.append(_finding("HTTP response", "Medium", f"Website returned HTTP {response.status_code}.", "Review server logs and error handling."))
    checks.append({"name": "HTTP response", "passed": response.status_code < 500,
                   "severity": "Info" if response.status_code < 500 else "Medium",
                   "message": f"Website returned HTTP {response.status_code}."})
    if response.is_redirect:
        location = response.headers.get("location", "")
        checks.append({"name": "Redirect", "passed": True, "severity": "Info",
                       "message": f"Redirect detected; destination was not followed: {location[:180]}"})

    # Score is a transparent heuristic, not a guarantee that the site is safe.
    weights = {"Critical": 25, "High": 15, "Medium": 8, "Low": 3}
    score = max(0, 100 - sum(weights.get(item["severity"], 0) for item in findings))
    result = {
        "target": body.url, "host": host, "resolved_addresses": addresses,
        "http_status": response.status_code, "server": response.headers.get("server", "Not disclosed"),
        "technologies": [], "score": score, "risk": "Good" if score >= 85 else "Needs attention" if score >= 60 else "High risk",
        "checks": checks, "findings": findings,
        "limitations": ["Passive checks only; no exploit attempts, port scans, crawling, or source-code analysis.",
                        "A passing result does not prove that a website or its software is secure."],
    }
    with get_connection() as conn:
        cursor = conn.execute("INSERT INTO security_scans(target, score, result_json) VALUES (?, ?, ?)",
                              (body.url, score, json.dumps(result)))
        result["scan_id"] = cursor.lastrowid
    return result


@router.get("/history")
def scan_history(limit: int = 20):
    limit = min(max(limit, 1), 100)
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT id, target, score, created_at FROM security_scans ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
    return {"scans": [dict(row) for row in rows]}
