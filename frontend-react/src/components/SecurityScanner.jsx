import { useState } from "react";
import { ShieldCheck, Search, AlertTriangle, CheckCircle2, Download, Globe, LockKeyhole, RefreshCw } from "lucide-react";
import "./SecurityScanner.css";

const API_BASE = (import.meta.env.VITE_AURA_API_URL || "").replace(/\/$/, "");

function severityClass(value) {
  return (value || "info").toLowerCase();
}

export default function SecurityScanner({ backendOnline = true }) {
  const [url, setUrl] = useState("");
  const [result, setResult] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function runScan(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    setResult(null);
    try {
      const response = await fetch(`${API_BASE}/api/security/scan`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ url }),
      });
      const data = await response.json();
      if (!response.ok) throw new Error(data.detail || "Scan failed.");
      setResult(data);
    } catch (err) {
      setError(err.message || "Unable to complete scan.");
    } finally {
      setBusy(false);
    }
  }

  function downloadReport() {
    if (!result) return;
    const blob = new Blob([JSON.stringify(result, null, 2)], { type: "application/json" });
    const link = document.createElement("a");
    link.href = URL.createObjectURL(blob);
    link.download = `aura-security-report-${result.scan_id || "scan"}.json`;
    link.click();
    URL.revokeObjectURL(link.href);
  }

  const counts = result?.findings?.reduce((all, item) => {
    const key = item.severity.toLowerCase();
    all[key] = (all[key] || 0) + 1;
    return all;
  }, {}) || {};

  return (
    <main className="aura-security-page">
      <div className="aura-security-heading">
        <div className="aura-security-icon"><ShieldCheck size={23} /></div>
        <div>
          <p className="aura-security-eyebrow">AURA MODULE</p>
          <h1>AURA Secure</h1>
          <p className="aura-security-subtitle">Understand a website's visible security posture.</p>
        </div>
      </div>

      <section className="aura-security-panel">
        <div className="aura-security-panel-title">
          <Globe size={17} />
          <div><strong>Website assessment</strong><span>Passive checks only · No exploit attempts</span></div>
        </div>
        <form className="aura-security-form" onSubmit={runScan}>
          <label htmlFor="aura-security-url">Public website URL</label>
          <div className="aura-security-input-row">
            <input id="aura-security-url" type="url" placeholder="https://example.com" value={url}
              onChange={(event) => setUrl(event.target.value)} required maxLength={2048} />
            <button type="submit" disabled={busy || !backendOnline}>
              {busy ? <RefreshCw className="aura-spin" size={16} /> : <Search size={16} />}
              {busy ? "Scanning" : "Scan website"}
            </button>
          </div>
          {!backendOnline && <p className="aura-security-error">Connect to the AURA backend to start a scan.</p>}
          {error && <p className="aura-security-error" role="alert">{error}</p>}
          <p className="aura-security-hint"><LockKeyhole size={13} /> Only public hosts on standard HTTP/HTTPS ports are accepted.</p>
        </form>
      </section>

      {result && (
        <div className="aura-security-results">
          <section className="aura-security-score-panel">
            <div>
              <span className="aura-security-eyebrow">ASSESSMENT SCORE</span>
              <div className="aura-security-score">{result.score}<small>/100</small></div>
              <strong>{result.risk}</strong>
              <p>{result.target}</p>
            </div>
            <div className="aura-security-score-mark"><ShieldCheck size={42} /></div>
          </section>

          <div className="aura-security-stats">
            <div><strong>{counts.critical || 0}</strong><span>Critical</span></div>
            <div><strong>{counts.high || 0}</strong><span>High</span></div>
            <div><strong>{counts.medium || 0}</strong><span>Medium</span></div>
            <div><strong>{result.checks.filter((item) => item.passed).length}</strong><span>Passed checks</span></div>
          </div>

          <section className="aura-security-panel">
            <div className="aura-security-section-title"><h2>Findings</h2><button type="button" className="aura-security-download" onClick={downloadReport}><Download size={15} /> Export JSON</button></div>
            {result.findings.length === 0 ? (
              <p className="aura-security-empty"><CheckCircle2 size={18} /> No issues were identified by these passive checks.</p>
            ) : result.findings.map((item, index) => (
              <article className="aura-security-finding" key={`${item.check}-${index}`}>
                <div className={`aura-severity-dot ${severityClass(item.severity)}`} />
                <div><div className="aura-security-finding-title"><strong>{item.check}</strong><span className={`aura-severity-label ${severityClass(item.severity)}`}>{item.severity}</span></div>
                  <p>{item.message}</p><small>Recommendation: {item.recommendation}</small>
                </div>
              </article>
            ))}
          </section>

          <section className="aura-security-panel">
            <h2>Technical checks</h2>
            <div className="aura-security-checks">{result.checks.map((item, index) => (
              <div className="aura-security-check" key={`${item.name}-${index}`}>
                {item.passed ? <CheckCircle2 size={16} /> : <AlertTriangle size={16} />}
                <span>{item.name}</span><small>{item.message}</small>
              </div>
            ))}</div>
            <p className="aura-security-meta">HTTP {result.http_status} · Server: {result.server} · Scan #{result.scan_id}</p>
          </section>
          <p className="aura-security-disclaimer">{result.limitations.join(" ")}</p>
        </div>
      )}
    </main>
  );
}
