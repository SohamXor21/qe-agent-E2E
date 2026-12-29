"""Configuration loading. All paths in qe_config.json are relative to the config file's folder."""
import copy
import json
import os
import re
from pathlib import Path



PROJECT_ROOT = Path(__file__).resolve().parent.parent
# Jira issue key (DEMO-1) or Zephyr Scale test case key (BUTSAM-T285000)
ISSUE_RE = re.compile(r"^[A-Z][A-Z0-9_]*-T?\d+$")
ZEPHYR_RE = re.compile(r"^[A-Z][A-Z0-9_]*-T\d+$")



DEFAULTS = {
    "provider": "kiro",
    "framework_repo": "../qe-demo-project",
    "framework_dirs": {
        "features": "src/test/resources/features",
        "steps": "src/test/java/steps",
        "pages": "src/test/java/pages",
    },
    "test_command": "mvn -q test -Dcucumber.filter.tags=@{issue}",
    "test_reports_glob": "target/surefire-reports/TEST-*.xml",
    "qa_base_url_env": "QA_BASE_URL",
    "qa_url_allowlist": ["localhost", "127.0.0.1"],
    # Name of the Zephyr MCP server in Kiro/Copilot mcp.json. Override in qe_config.local.json
    # if your server has another name; set to "" to disable Zephyr tools.
    "zephyr_mcp_server": "zephyr",
    "max_heal_attempts": 2,
    "stage_timeout_sec": 1800,
    "test_timeout_sec": 3600,
    "router": {"light_max": 8, "standard_max": 20},
    "fixed_tiers": {
        "orchestrator": "light",
        "requirement": "light",
        "framework": "standard",
        "reporter": "light",
        "publisher": "light",
        "healer_min": "standard",
    },
    "models": {
        "kiro": {"light": None, "standard": None, "heavy": None},
        "copilot": {"light": None, "standard": None, "heavy": None},
    },
    "kiro": {"command": "kiro-cli", "extra_args": []},
    "copilot": {
        "command": "copilot",
        "extra_args": ["--add-dir", "{framework_repo}"],
        "allow_tools": ["write", "atlassian", "zephyr", "playwright"],
        "deny_tools": ["shell(git:*)", "shell(gh:*)", "shell(rm:*)", "shell(del:*)",
                       "shell(Remove-Item:*)", "shell(mvn:*)"],
    },
    "git": {"enabled": True, "base_branch": "main", "branch_prefix": "qe/",
            "remote": "origin", "create_pr": True},
    "framework_index": {"use_ai": False},
}




def _merge(base, override):
    out = copy.deepcopy(base)
    for key, value in override.items():
        if key.startswith("_"):
            continue
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = _merge(out[key], value)
        else:
            out[key] = value
    return out




class Config:
    def __init__(self, data, path):
        self.data = data
        self.path = Path(path).resolve()
        self.root = self.path.parent



    def __getitem__(self, key):
        return self.data[key]



    def get(self, key, default=None):
        return self.data.get(key, default)



    @property
    def framework_repo(self):
        p = Path(self.data["framework_repo"])
        return (p if p.is_absolute() else self.root / p).resolve()



    def fdir(self, name):
        return (self.framework_repo / self.data["framework_dirs"][name]).resolve()



    def artifacts(self, issue=None):
        base = self.root / "artifacts"
        return base / issue if issue else base



    def reports(self, issue):
        return self.root / "reports" / issue



    def qa_base_url(self):
        return os.environ.get(self.data["qa_base_url_env"], "").strip()



    def model(self, provider, tier):
        return (self.data.get("models", {}).get(provider) or {}).get(tier)




def load_config(path=None):
    p = Path(path) if path else Path(os.environ.get("QE_CONFIG") or PROJECT_ROOT / "qe_config.json")
    if not p.exists():
        raise FileNotFoundError(f"Config file not found: {p}")
    data = _merge(DEFAULTS, json.loads(p.read_text(encoding="utf-8-sig")))
    return Config(data, p)




def check_issue(key):
    key = (key or "").strip().upper()
    if not ISSUE_RE.match(key):
        raise ValueError(f"'{key}' is not a valid Jira issue key or Zephyr test case key "
                         f"(expected e.g. DEMO-1 or BUTSAM-T285000)")
    return key




def is_zephyr_key(key):
    """True for Zephyr Scale test case keys such as BUTSAM-T285000."""
    return bool(ZEPHYR_RE.match((key or "").strip().upper()))