"""Deterministic framework scan (0 tokens): existing step definitions, page objects, features, runners."""
import hashlib
import json
import re
import time

STEP_RE = re.compile(r'@(?:Given|When|Then|And|But)\s*\(\s*"((?:[^"\\]|\\.)*)"')
CLASS_RE = re.compile(r"\bclass\s+([A-Za-z_][A-Za-z0-9_]*)")
SKIP = {"target", "build", ".git", "node_modules", ".idea", ".gradle", "out"}
SUFFIXES = {".java", ".feature"}


def _files(repo):
    for p in repo.rglob("*"):
        if p.suffix in SUFFIXES and p.is_file() and not (SKIP & set(p.relative_to(repo).parts)):
            yield p


def build_index(cfg):
    repo = cfg.framework_repo
    if not repo.exists():
        raise FileNotFoundError(f"Framework repo not found: {repo} (set 'framework_repo' in qe_config.json)")
    steps, step_files, pages, features, runners = [], [], [], [], []
    h = hashlib.sha1()
    for p in sorted(_files(repo)):
        rel = p.relative_to(repo).as_posix()
        st = p.stat()
        h.update(f"{rel}|{st.st_size}|{st.st_mtime_ns}".encode())
        if p.suffix == ".feature":
            features.append(rel)
            continue
        text = p.read_text(encoding="utf-8", errors="replace")
        found = [s.replace('\\"', '"').replace("\\\\", "\\") for s in STEP_RE.findall(text)]
        if found:
            steps.extend(found)
            step_files.append(rel)
        m = CLASS_RE.search(text)
        if m and (m.group(1).endswith("Page") or "/pages/" in "/" + rel.lower()):
            pages.append(m.group(1))
        if "@CucumberOptions" in text or "@Suite" in text:
            runners.append(rel)
    pom = repo / "pom.xml"
    build = (pom.read_text(encoding="utf-8", errors="replace") if pom.exists() else "").lower()
    return {
        "framework_repo": str(repo),
        "build_tool": "maven" if pom.exists() else ("gradle" if (repo / "build.gradle").exists() else "unknown"),
        "uses_playwright": "playwright" in build,
        "uses_cucumber": "cucumber" in build,
        "dirs": {k: str(cfg.fdir(k)) for k in ("features", "steps", "pages")},
        "existing_steps": sorted(set(steps)),
        "step_files": step_files,
        "page_objects": sorted(set(pages)),
        "feature_files": features,
        "runners": runners,
        "fingerprint": h.hexdigest(),
        "built_at": time.strftime("%Y-%m-%d %H:%M:%S"),
    }


def save_index(cfg, index, issue_dir=None):
    shared = cfg.artifacts() / "_framework"
    shared.mkdir(parents=True, exist_ok=True)
    text = json.dumps(index, indent=2)
    (shared / "framework-index.json").write_text(text, encoding="utf-8")
    if issue_dir:
        (issue_dir / "framework-index.json").write_text(text, encoding="utf-8")
