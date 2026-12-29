"""Generates Kiro (.kiro/agents/*.json) and Copilot (.github/agents/*.agent.md) agent files
from the single source of truth in prompts/*.md and the model tiers in qe_config.json."""
import json
from pathlib import Path



from .router import TIERS



ROUTED = {"dom", "automation", "healer"} # these get light/standard/heavy variants

# Roles that read Jira and therefore also need the Zephyr MCP tools (for PROJECT-T123 test case keys).
ZEPHYR_ROLES = {"requirement", "publisher"}



ROLES = {
    "orchestrator": {"desc": "Entry point: automates a Jira issue or Zephyr test case end-to-end by running the qe_agent pipeline and showing results.",
                     "kiro_tools": ["read", "shell"], "kiro_allowed": ["read"]},
    "requirement": {"desc": "Reads a Jira issue (Atlassian MCP) or a Zephyr test case (Zephyr MCP) and writes structured, testable requirements JSON.",
                    "kiro_tools": ["read", "write", "@atlassian"], "kiro_allowed": ["read", "write", "@atlassian"]},
    "framework": {"desc": "Summarises conventions of the existing Playwright + Cucumber + Java framework.",
                  "kiro_tools": ["read", "write", "grep", "glob"], "kiro_allowed": ["read", "write", "grep", "glob"]},
    "dom": {"desc": "Finds stable Playwright locators for the pages a Jira issue or Zephyr test case touches.",
            "kiro_tools": ["read", "write", "@playwright"], "kiro_allowed": ["read", "write", "@playwright"]},
    "automation": {"desc": "Writes Cucumber feature files, Java step definitions and page objects that follow the framework.",
                   "kiro_tools": ["read", "write", "grep", "glob"], "kiro_allowed": ["read", "write", "grep", "glob"]},
    "healer": {"desc": "Analyses failed test runs and applies minimal fixes to generated test code.",
               "kiro_tools": ["read", "write", "grep", "glob", "@playwright"], "kiro_allowed": ["read", "write", "grep", "glob", "@playwright"]},
    "reporter": {"desc": "Summarises a QE run into a report, a Jira comment draft and a PR description.",
                 "kiro_tools": ["read", "write"], "kiro_allowed": ["read", "write"]},
    "publisher": {"desc": "Posts the approved QE result comment to the Jira issue (or the Jira issue linked to a Zephyr test case) via Atlassian MCP.",
                  "kiro_tools": ["read", "write", "@atlassian"], "kiro_allowed": ["read", "write", "@atlassian"]},
}




def agent_name(role, tier):
    return f"qe-{role}-{tier}" if role in ROUTED else f"qe-{role}"




def _variants(cfg, role):
    if role in ROUTED:
        return [(t, agent_name(role, t)) for t in TIERS]
    tier = cfg["fixed_tiers"].get(role, "light")
    return [(tier, agent_name(role, tier))]




def _zephyr_server(cfg):
    """Name of the Zephyr MCP server in mcp.json (config key 'zephyr_mcp_server'; empty = disabled)."""
    return (cfg.get("zephyr_mcp_server") or "").strip()




def _tools(meta, role, zserver):
    tools, allowed = list(meta["kiro_tools"]), list(meta["kiro_allowed"])
    if zserver and role in ZEPHYR_ROLES:
        z = f"@{zserver}"
        if z not in tools:
            tools.append(z)
        if z not in allowed:
            allowed.append(z)
    return tools, allowed




def generate(cfg, out_root, prompts_dir):
    out_root, prompts_dir = Path(out_root), Path(prompts_dir)
    kdir, gdir = out_root / ".kiro" / "agents", out_root / ".github" / "agents"
    kdir.mkdir(parents=True, exist_ok=True)
    gdir.mkdir(parents=True, exist_ok=True)
    for old in list(kdir.glob("qe-*.json")) + list(gdir.glob("qe-*.agent.md")):
        old.unlink()
    zserver = _zephyr_server(cfg)
    written = []
    for role, meta in ROLES.items():
        base = (prompts_dir / f"{role}.md").read_text(encoding="utf-8")
        base = base.replace("{{ZEPHYR_SERVER}}", zserver or "zephyr")
        tools, allowed = _tools(meta, role, zserver)
        for tier, name in _variants(cfg, role):
            desc = meta["desc"] + ("" if role not in ROUTED else f" ({tier} tier)")
            # ---- Kiro ----
            kp = base.replace("{{PROVIDER}}", "kiro")
            k = {"name": name, "description": desc, "prompt": kp, "tools": tools,
                 "allowedTools": allowed, "includeMcpJson": True}
            model = cfg.model("kiro", tier)
            if model:
                k["model"] = model
            if role == "orchestrator":
                k["permissions"] = {"rules": [{"capability": "shell", "effect": "allow", "match": [
                    "python -m qe_agent *", ".venv\\Scripts\\python.exe -m qe_agent *", ".venv/bin/python -m qe_agent *"]}]}
            (kdir / f"{name}.json").write_text(json.dumps(k, indent=2), encoding="utf-8")
            # ---- GitHub Copilot ----
            front = [f"name: {name}", f"description: {json.dumps(desc)}"]
            cmodel = cfg.model("copilot", tier)
            if cmodel:
                front.append(f"model: {cmodel}")
            body = base.replace("{{PROVIDER}}", "copilot")
            (gdir / f"{name}.agent.md").write_text("---\n" + "\n".join(front) + "\n---\n\n" + body, encoding="utf-8")
            written.append(name)
    return written