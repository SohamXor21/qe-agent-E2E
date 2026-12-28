"""Stands in for `mvn test` in the offline demo: counts scenarios tagged @ISSUE and writes a Surefire XML.
Set QE_DEMO_FAIL_ONCE=1 to make the first run fail so you can see the healing loop."""
import argparse
import os
import re
import sys
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("--issue", required=True)
issue = ap.parse_args().issue
repo = Path.cwd()
features = [p for p in repo.rglob("*.feature") if "target" not in p.parts
            and f"@{issue}" in p.read_text(encoding="utf-8")]
scenarios = []
for p in features:
    scenarios += re.findall(r"^\s*Scenario(?: Outline)?:\s*(.+)$", p.read_text(encoding="utf-8"), re.M)

fail = 0
marker = repo / "target" / f".failed-once-{issue}"
if os.environ.get("QE_DEMO_FAIL_ONCE") == "1" and not marker.exists():
    marker.parent.mkdir(parents=True, exist_ok=True)
    marker.write_text("x")
    fail = 1

out = repo / "target" / "surefire-reports"
out.mkdir(parents=True, exist_ok=True)
cases = []
for i, name in enumerate(scenarios):
    failure = '<failure message="TimeoutError: locator.click: Timeout 30000ms exceeded (loginButton)"/>' if fail and i == 0 else ""
    cases.append(f'  <testcase classname="{issue}" name="{name.strip()}">{failure}</testcase>')
xml = (f'<?xml version="1.0" encoding="UTF-8"?>\n<testsuite name="{issue}" tests="{len(scenarios)}" '
       f'failures="{fail}" errors="0" skipped="0">\n' + "\n".join(cases) + "\n</testsuite>\n")
(out / f"TEST-{issue}.xml").write_text(xml, encoding="utf-8")
print(f"Tests run: {len(scenarios)}, Failures: {fail}, Errors: 0, Skipped: 0")
sys.exit(1 if fail else 0)
