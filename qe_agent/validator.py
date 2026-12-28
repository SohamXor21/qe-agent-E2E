"""Strict checks for every artifact an AI agent writes. Nothing moves forward without passing these."""
import json
from pathlib import Path
from urllib.parse import urlparse


class ArtifactError(Exception):
    pass


SHAPES = {
    "requirements": {"key": str, "summary": str, "acceptance_criteria": list,
                     "test_scenarios": list, "pages": list},
    "framework_notes": {"conventions": list, "notes": str},
    "locators": {"pages": list},
    "generated_files": {"files": list},
    "heal": {"root_cause": str, "changes": list},
    "report": {"summary": str, "jira_comment": str, "pr_title": str, "pr_body": str},
    "publish": {"comment_posted": bool},
}


def load_json(path):
    path = Path(path)
    if not path.exists():
        raise ArtifactError(f"{path.name} was not created")
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except json.JSONDecodeError as e:
        raise ArtifactError(f"{path.name} is not valid JSON: {e}") from e
    if not isinstance(data, dict):
        raise ArtifactError(f"{path.name} must contain a JSON object")
    return data


def check_shape(name, data):
    for key, typ in SHAPES[name].items():
        if key not in data:
            raise ArtifactError(f"{name}: missing key '{key}'")
        if not isinstance(data[key], typ):
            raise ArtifactError(f"{name}: '{key}' must be {typ.__name__}")


def host_allowed(url, allowlist):
    host = (urlparse(url).hostname or "").lower()
    return bool(host) and any(host == a.lower() or host.endswith("." + a.lower()) for a in allowlist)


def safe_repo_path(rel, cfg):
    """Resolve a path and make sure it is inside the allowed test folders of the framework repo."""
    p = Path(rel)
    full = (p if p.is_absolute() else cfg.framework_repo / p).resolve()
    allowed = [cfg.fdir(n) for n in ("features", "steps", "pages")]
    if not any(full == d or d in full.parents for d in allowed):
        raise ArtifactError(f"file outside the allowed test folders: {rel}")
    return full


def validate(name, path, cfg, issue):
    data = load_json(path)
    check_shape(name, data)

    if name == "requirements":
        if data["key"].strip().upper() != issue:
            raise ArtifactError(f"requirements: key '{data['key']}' does not match {issue}")
        if not data["test_scenarios"]:
            raise ArtifactError("requirements: no test scenarios")
        for i, s in enumerate(data["test_scenarios"], 1):
            if not isinstance(s, dict) or not isinstance(s.get("name"), str) \
                    or not isinstance(s.get("steps"), list) or not s["steps"]:
                raise ArtifactError(f"requirements: scenario {i} needs 'name' and non-empty 'steps'")

    elif name == "locators":
        allow = cfg["qa_url_allowlist"]
        for pg in data["pages"]:
            if not isinstance(pg, dict) or "name" not in pg or not isinstance(pg.get("elements"), list):
                raise ArtifactError("locators: each page needs 'name' and 'elements'")
            url = pg.get("url") or ""
            if url and not host_allowed(url, allow):
                raise ArtifactError(f"locators: URL not in QA allow-list: {url}")
            for el in pg["elements"]:
                if not isinstance(el, dict) or not all(k in el for k in ("name", "strategy", "value")):
                    raise ArtifactError(f"locators: element on page '{pg['name']}' needs name/strategy/value")

    elif name == "generated_files":
        if not data["files"]:
            raise ArtifactError("generated_files: no files listed")
        tagged = False
        for f in data["files"]:
            full = safe_repo_path(f, cfg)
            if not full.exists():
                raise ArtifactError(f"generated file missing on disk: {f}")
            if full.suffix == ".feature" and f"@{issue}" in full.read_text(encoding="utf-8", errors="replace"):
                tagged = True
        if not tagged:
            raise ArtifactError(f"generated_files: no .feature file tagged @{issue}")

    elif name == "heal":
        for c in data["changes"]:
            if not isinstance(c, dict) or "file" not in c:
                raise ArtifactError("heal: each change needs 'file'")
            safe_repo_path(c["file"], cfg)

    return data
