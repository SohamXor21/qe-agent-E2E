"""Environment checks: `python -m qe_agent doctor`."""
import shutil
import sys

from .validator import host_allowed


def run_doctor(cfg, provider=None):
    provider = (provider or cfg["provider"]).lower()
    rows = []

    def chk(name, ok, detail, required=True):
        rows.append(("PASS" if ok else ("FAIL" if required else "WARN"), name, detail))

    chk("Python >= 3.10", sys.version_info >= (3, 10), sys.version.split()[0])
    uses_mvn = cfg["test_command"].strip().startswith("mvn")
    for tool, req in [("git", True), ("java", uses_mvn), ("mvn", uses_mvn), ("gh", False), ("npx", False)]:
        p = shutil.which(tool)
        chk(f"{tool} on PATH", bool(p), p or "not found", req)
    if provider == "kiro":
        p = shutil.which(cfg["kiro"]["command"])
        chk("kiro-cli on PATH", bool(p), p or "install Kiro CLI, then run: kiro-cli login")
    elif provider == "copilot":
        p = shutil.which(cfg["copilot"]["command"])
        chk("copilot on PATH", bool(p), p or "install GitHub Copilot CLI and sign in")
    repo = cfg.framework_repo
    chk("framework repo exists", repo.exists(), str(repo))
    chk("pom.xml in framework repo", (repo / "pom.xml").exists(), str(repo / "pom.xml"), uses_mvn)
    for d in ("features", "steps", "pages"):
        chk(f"{d} folder", cfg.fdir(d).exists(), str(cfg.fdir(d)), False)
    chk(".env file", (cfg.root / ".env").exists(), str(cfg.root / ".env"), False)
    url = cfg.qa_base_url()
    chk("QA_BASE_URL set", bool(url), url or "set it in .env", False)
    if url:
        chk("QA_BASE_URL in allow-list", host_allowed(url, cfg["qa_url_allowlist"]), str(cfg["qa_url_allowlist"]))
    chk("Kiro agents generated", (cfg.root / ".kiro/agents/qe-orchestrator.json").exists(),
        "run: python -m qe_agent sync-agents", provider == "kiro")
    chk("Copilot agents generated", (cfg.root / ".github/agents/qe-orchestrator.agent.md").exists(),
        "run: python -m qe_agent sync-agents", provider == "copilot")

    width = max(len(r[1]) for r in rows)
    print(f"\nqe-agent doctor  (provider: {provider}, config: {cfg.path})\n")
    for status, name, detail in rows:
        print(f"  [{status}] {name.ljust(width)}  {detail}")
    failed = [r for r in rows if r[0] == "FAIL"]
    print(f"\n{'All required checks passed.' if not failed else str(len(failed)) + ' required check(s) failed.'}")
    return 1 if failed else 0
