# AURA Secure – initial website scanner

AURA Secure is an opt-in module inside the existing AURA FastAPI + React/Vite application. It reuses HTTPX, Pydantic, SQLite, and the current frontend. It does not add another backend, database, or AI framework.

## Current implementation

- Enter a public HTTP(S) URL in the Security tab.
- Validate the URL and reject credentials, non-web schemes, non-standard ports, and non-public DNS/IP targets.
- Perform one HTTP GET without following redirects.
- For HTTPS, validate the TLS certificate chain and hostname using Python's default trust store.
- Check HSTS, CSP, X-Content-Type-Options, Referrer-Policy, and Permissions-Policy.
- Show HTTP status, response server header, findings, recommendations, and a transparent heuristic score.
- Store scan summaries in the existing SQLite database.
- Export the result as JSON from the React dashboard.

## API

- `POST /api/security/scan` with JSON body `{"url":"https://example.com"}`
- `GET /api/security/history?limit=20`

The scan endpoint is deliberately passive. It does not run port scans, exploit attempts, crawling, brute force, or arbitrary payloads. Redirect destinations are displayed but not followed.

## Important limitations

- This first version is a configuration and transport assessment, not a complete vulnerability scanner.
- The score is a simple weighted heuristic and must not be interpreted as a guarantee of safety or a formal compliance rating.
- Server headers do not reliably identify all software versions; technology fingerprinting is not implemented yet.
- Source-code/ZIP analysis, dependency CVE matching, AI-generated explanations, and PDF reports are future extensions.
- Public DNS is checked before the request, but this initial implementation does not pin the HTTP connection to the validated IP. Deploy behind a network egress policy that blocks private/link-local destinations before exposing the scanner to untrusted users.
- Only scan websites you own or are explicitly authorized to assess. The endpoint should be protected by authentication and rate limiting before public deployment.

## Tests

Run:

```powershell
.\.venv\Scripts\python.exe -m pytest -q tests/test_security_scanner.py
.\.venv\Scripts\python.exe -m pytest -q
cd frontend-react
npm run build
```
