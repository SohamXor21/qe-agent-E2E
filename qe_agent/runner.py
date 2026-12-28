"""Runs the test command (Maven by default) and parses JUnit/Surefire XML. No AI, no tokens."""
import glob
import os
import subprocess
import sys
import time
import xml.etree.ElementTree as ET



def run_tests(cfg, issue, attempt, log_dir, headless=True):  # CHANGED: headless parameter
    repo = cfg.framework_repo
    headless_value = "true" if headless else "false"  # NEW
    cmd = cfg["test_command"].format(issue=issue, python=f'"{sys.executable}"',
                                     headless=headless_value)  # CHANGED: {headless} placeholder
    env = {**os.environ, "HEADLESS": headless_value}  # NEW: read by the Java browser factory
    log = log_dir / f"tests-attempt{attempt}.log"
    start = time.time()
    try:
        proc = subprocess.run(cmd, shell=True, cwd=str(repo), capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=cfg["test_timeout_sec"],
                              env=env)  # CHANGED: pass env
        out, code = (proc.stdout or "") + "\n" + (proc.stderr or ""), proc.returncode
    except subprocess.TimeoutExpired:
        out, code = f"TIMEOUT after {cfg['test_timeout_sec']}s", -1
    log.write_text(f"$ {cmd}\n# HEADLESS={headless_value}\n\n{out}", encoding="utf-8")  # CHANGED


    totals = {"tests": 0, "failures": 0, "errors": 0, "skipped": 0}
    failed, found = [], 0
    for f in glob.glob(str(repo / cfg["test_reports_glob"])):
        if os.path.getmtime(f) < start - 1:
            continue # stale report from an earlier run
        try:
            root = ET.parse(f).getroot()
        except ET.ParseError:
            continue
        for suite in ([root] if root.tag == "testsuite" else root.findall("testsuite")):
            found += 1
            for k in totals:
                totals[k] += int(float(suite.get(k, 0) or 0))
            for tc in suite.iter("testcase"):
                bad = tc.find("failure")
                if bad is None:
                    bad = tc.find("error")
                if bad is not None and len(failed) < 20:
                    failed.append({"name": tc.get("name"), "class": tc.get("classname"),
                                   "message": (bad.get("message") or bad.text or "")[:500]})


    passed = code == 0 and totals["failures"] == 0 and totals["errors"] == 0
    if found and totals["tests"] == 0:
        passed = False # reports exist but nothing ran (wrong tag?)
    return {"attempt": attempt, "command": cmd, "exit_code": code, "reports_found": found, **totals,
            "passed": passed, "failed_cases": failed, "log": str(log),
            "headless": headless,  # NEW
            "note": "" if found else "no test report files found; result based on exit code",
            "tail": out[-3000:]}