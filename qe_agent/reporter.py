"""Deterministic HTML report + summary.md (0 tokens). The AI-written summary is embedded if present."""
import html
import json
from pathlib import Path



def _load(p):
    try:
        return json.loads(Path(p).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}



def write_reports(cfg, issue, record):
    art, out = cfg.artifacts(issue), cfg.reports(issue)
    out.mkdir(parents=True, exist_ok=True)
    report, gen = _load(art / "report.json"), _load(art / "generated_files.json")
    tests = record.get("tests", [])
    last = tests[-1] if tests else {}
    status = record.get("status", "unknown").upper()
    color = {"PASSED": "#2f855a", "GENERATED": "#2f855a",
             "FAILED": "#c53030", "ERROR": "#c05621"}.get(status, "#4a5568")
    e = html.escape
    browser = record.get("browser_mode")  # NEW: "headed" / "headless" (only set when tests ran)
    browser_html = f" &middot; Browser: <b>{e(browser)}</b>" if browser else ""  # NEW


    stage_rows = "".join(
        f"<tr><td>{e(s['stage'])}</td><td>{e(s['agent'])}</td><td>{e(s['tier'])}</td>"
        f"<td>{s['seconds']}</td><td>{e(s['status'])}</td><td>{e(s.get('error', ''))}</td></tr>"
        for s in record.get("stages", []))
    test_rows = "".join(
        f"<tr><td>{t['attempt']}</td><td>{t['tests']}</td><td>{t['failures']}</td><td>{t['errors']}</td>"
        f"<td>{t['skipped']}</td><td>{'yes' if t['passed'] else 'no'}</td></tr>" for t in tests)
    fails = "".join(f"<li><b>{e(str(f['name']))}</b>: {e(f['message'])}</li>" for f in last.get("failed_cases", []))
    files = "".join(f"<li><code>{e(f)}</code></li>" for f in gen.get("files", []))


    page = f"""<!doctype html><html><head><meta charset="utf-8"><title>QE report {e(issue)}</title>
<style>body{{font-family:Segoe UI,Arial,sans-serif;margin:32px;color:#1f2933}}
.badge{{display:inline-block;padding:4px 12px;border-radius:12px;color:#fff;background:{color}}}
table{{border-collapse:collapse;margin:8px 0 20px}}td,th{{border:1px solid #cbd2d9;padding:6px 10px;text-align:left}}
th{{background:#f0f4f8}}code{{background:#f5f7fa;padding:1px 4px}}</style></head><body>
<h1>QE automation report: {e(issue)} <span class="badge">{status}</span></h1>
<p>Provider: <b>{e(record.get('provider', ''))}</b> &middot; Tier: <b>{e(str(record.get('tier', '')))}</b>
(score {e(str(record.get('score', '')))}){browser_html} &middot; Duration: {record.get('duration_sec', '')}s</p>
<h2>Summary</h2><p>{e(report.get('summary', record.get('error', '')))}</p>
<h2>Generated files</h2><ul>{files or '<li>none</li>'}</ul>
<h2>Test runs</h2>{'<p>NOT RUN</p>' if record.get('generation_only') else '<table><tr><th>Attempt</th><th>Tests</th><th>Failures</th><th>Errors</th><th>Skipped</th><th>Passed</th></tr>' + test_rows + '</table>'}
{('<h2>Failures (last run)</h2><ul>' + fails + '</ul>') if fails else ''}
<h2>Agent stages</h2><table><tr><th>Stage</th><th>Agent</th><th>Tier</th><th>Seconds</th><th>Status</th><th>Error</th></tr>{stage_rows}</table>
<p>Logs: <code>{e(str(art / 'logs'))}</code></p></body></html>"""  # CHANGED: {browser_html} in header line
    (out / "report.html").write_text(page, encoding="utf-8")


    heals = sum(1 for s in record.get("stages", []) if s["stage"] == "healer" and s["status"] == "ok")
    md = [f"# QE run: {issue}", "", f"- Status: **{status}**",
          f"- Provider: {record.get('provider')} | Tier: {record.get('tier')} (score {record.get('score')})"]
    if browser:  # NEW
        md.append(f"- Browser: {browser}")
    if record.get("generation_only"):
        md.append("- Tests: NOT RUN")
    elif last:
        md.append(f"- Tests: {last['tests']} run, {last['failures']} failed, {last['errors']} errors "
                  f"(test runs: {len(tests)}, healing attempts: {heals})")
    if record.get("error"):
        md.append(f"- Error: {record['error']}")
    if gen.get("files"):
        md.append("- Files:")
        md += [f" - {f}" for f in gen["files"]]
    if report.get("summary"):
        md += ["", report["summary"]]
    md += ["", f"Report: {out / 'report.html'}", f"Logs: {art / 'logs'}"]
    if status == "PASSED":
        md += ["", f"Next step (after review): python -m qe_agent publish {issue}"]
    (art / "summary.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    return out / "report.html"