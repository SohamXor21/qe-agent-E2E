"""The pipeline: requirement -> framework index -> route -> DOM -> automation -> tests (+healing) -> report -> publish."""
import json
import sys
import time


from . import console as c
from . import gitops
from .agentgen import ROUTED, agent_name
from .framework_index import build_index, save_index
from .providers import ProviderError
from .reporter import write_reports
from .router import choose_tier, escalate, max_tier, score
from .runner import run_tests
from .validator import ArtifactError, load_json, safe_repo_path, validate



class StageFailed(Exception):
    pass



STAGE_OUTPUT = {
    "requirement": ("requirements.json", "requirements"),
    "framework": ("framework-notes.json", "framework_notes"),
    "dom": ("locators.json", "locators"),
    "automation": ("generated_files.json", "generated_files"),
    "healer": ("heal.json", "heal"),
    "reporter": ("report.json", "report"),
    "publisher": ("publish.json", "publish"),
}



def _now():
    return time.strftime("%Y-%m-%d %H:%M:%S")



class Pipeline:
    def __init__(self, cfg, issue, provider):
        self.cfg, self.issue, self.provider = cfg, issue, provider
        self.art = cfg.artifacts(issue)
        self.logs = self.art / "logs"
        self.logs.mkdir(parents=True, exist_ok=True)
        self.record_path = self.art / "run.json"
        self.record = json.loads(self.record_path.read_text(encoding="utf-8")) if self.record_path.exists() else {}
        self.headless = True  # NEW: default until run() chooses a browser mode


    def save(self):
        self.record_path.write_text(json.dumps(self.record, indent=2), encoding="utf-8")


    def message(self, role, output):
        cfg = self.cfg
        return "; ".join([
            f"QE stage '{role}' for Jira issue {self.issue}",
            f"ISSUE={self.issue}", f"ARTIFACTS_DIR={self.art}", f"OUTPUT_FILE={output}",
            f"FRAMEWORK_REPO={cfg.framework_repo}", f"FEATURES_DIR={cfg.fdir('features')}",
            f"STEPS_DIR={cfg.fdir('steps')}", f"PAGES_DIR={cfg.fdir('pages')}",
            f"QA_BASE_URL={cfg.qa_base_url() or 'not set'}",
            "Follow your agent instructions and AGENTS.md. Write OUTPUT_FILE as valid JSON. "
            "Reply with one line: DONE or FAILED and the reason"])


    def stage(self, role, tier):
        fname, schema = STAGE_OUTPUT[role]
        out = (self.cfg.artifacts() / "_framework" / fname) if role == "framework" else self.art / fname
        current, tries, retried = tier, 0, False
        while True:
            tries += 1
            if out.exists():
                out.unlink()
            ctx = {"role": role, "issue": self.issue, "output": out, "art": self.art,
                   "message": self.message(role, out)}
            log = self.logs / f"{role}-{current}-try{tries}.log"
            c.info(f" -> {agent_name(role, current)} [{current}]")
            meta = self.provider.run(role, current, ctx, log, self.cfg["stage_timeout_sec"])
            entry = {"stage": role, "tier": current, "agent": meta["agent"], "seconds": meta["seconds"],
                     "exit_code": meta["exit_code"], "log": str(log)}
            try:
                data = validate(schema, out, self.cfg, self.issue)
                entry["status"] = "ok"
                self.record.setdefault("stages", []).append(entry)
                self.save()
                return data
            except ArtifactError as e:
                entry.update(status="invalid", error=str(e))
                self.record.setdefault("stages", []).append(entry)
                self.save()
                c.warn(f"{role} output rejected: {e}")
                nxt = escalate(current) if role in ROUTED else None
                if nxt:
                    c.info(f" escalating {role} to {nxt} tier")
                    current = nxt
                    continue
                if role not in ROUTED and not retried:
                    retried = True
                    c.info(f" retrying {role} once")
                    continue
                raise StageFailed(f"{role} failed after {tries} attempt(s): {e} (log: {log})")


    def _choose_headless(self, browser_mode):  # NEW
        """Flag wins; otherwise ask in an interactive terminal; otherwise use the config default."""
        if browser_mode in ("headed", "headless"):
            return browser_mode == "headless"
        default = self.cfg.get("browser_mode_default", "headless")
        if not sys.stdin or not sys.stdin.isatty():
            return default != "headed"
        ans = input(f"Run browser headed or headless? [{default}]: ").strip().lower()
        if not ans:
            return default != "headed"
        return ans not in ("headed", "h", "visible")


    def _tests(self, attempt):
        res = run_tests(self.cfg, self.issue, attempt, self.logs, headless=self.headless)  # CHANGED
        self.record.setdefault("tests", []).append({k: v for k, v in res.items() if k != "tail"})
        self.save()
        (self.art / "test-results.json").write_text(json.dumps(res, indent=2), encoding="utf-8")
        msg = f"attempt {attempt}: {res['tests']} run, {res['failures']} failed, {res['errors']} errors"
        (c.ok if res["passed"] else c.warn)(msg + (f" ({res['note']})" if res["note"] else ""))
        return res


    def run(self, forced_tier=None, publish_mode="ask", generate_only=False, browser_mode=None):  # CHANGED
        cfg, t0 = self.cfg, time.time()
        self.record = {"issue": self.issue, "provider": self.provider.name, "started": _now(),
                       "status": "running", "stages": [], "tests": [],
                       "generation_only": generate_only}
        for stale in ("test-results.json", "heal.json", "report.json", "publish.json",
                      "generated_files.json"):
            (self.art / stale).unlink(missing_ok=True)
        self.save()
        c.info(f"QE AUTOMATION SYSTEM | issue {self.issue} | provider {self.provider.name}")
        try:
            c.step(1, 7, "Requirement agent (Jira)")
            req = self.stage("requirement", cfg["fixed_tiers"]["requirement"])
            c.ok(f"{len(req['test_scenarios'])} scenario(s), {len(req['acceptance_criteria'])} acceptance criteria")


            c.step(2, 7, "Framework analysis")
            index = build_index(cfg)
            save_index(cfg, index, self.art)
            c.ok(f"{len(index['existing_steps'])} existing steps, {len(index['page_objects'])} page objects (scan, 0 tokens)")
            if cfg["framework_index"].get("use_ai"):
                if (cfg.artifacts() / "_framework" / "framework-notes.json").exists():
                    c.ok("framework notes reused from cache")
                else:
                    self.stage("framework", cfg["fixed_tiers"]["framework"])


            c.step(3, 7, "Complexity routing")
            total, details = score(req, index)
            tier = forced_tier or choose_tier(total, cfg)
            self.record.update(score=total, score_details=details, tier=tier)
            self.save()
            c.ok(f"score {total} -> {tier} tier{' (forced)' if forced_tier else ''}; "
                 f"{details['reused_steps']} step(s) reused, {len(details['new_steps'])} new")
            if not generate_only:
                branch = gitops.prepare_branch(cfg, self.issue)
                if branch:
                    c.ok(f"framework repo on branch {branch}")


            c.step(4, 7, "DOM / locator agent")
            loc = self.stage("dom", tier)
            c.ok(f"{sum(len(p['elements']) for p in loc['pages'])} locator(s) on {len(loc['pages'])} page(s)")


            c.step(5, 7, "Automation development agent")
            gen = self.stage("automation", tier)
            for f in gen["files"]:
                c.ok(f"wrote {f}")


            if generate_only:
                self.record.update(status="generated", changed_paths=gen["files"])
            else:
                c.step(6, 7, "Run tests (+ healing)")
                self.headless = self._choose_headless(browser_mode)  # NEW
                self.record["browser_mode"] = "headless" if self.headless else "headed"  # NEW
                self.save()  # NEW
                c.ok(f"browser mode: {self.record['browser_mode']}")  # NEW
                attempt = 1
                res = self._tests(attempt)
                heal_tier = max_tier(tier, cfg["fixed_tiers"]["healer_min"])
                while not res["passed"] and attempt <= cfg["max_heal_attempts"]:
                    heal = self.stage("healer", heal_tier)
                    c.ok(f"healer: {heal['root_cause'][:140]}")
                    attempt += 1
                    res = self._tests(attempt)
                    heal_tier = escalate(heal_tier) or heal_tier


                c.step(7, 7, "Reporter agent")
                self.stage("reporter", cfg["fixed_tiers"]["reporter"])
                self.record["status"] = "passed" if res["passed"] else "failed"
        except (StageFailed, ProviderError, FileNotFoundError, RuntimeError) as e:
            self.record.update(status="error", error=str(e))
            c.fail(str(e))
        finally:
            self.record["finished"] = _now()
            self.record["duration_sec"] = round(time.time() - t0, 1)
            self.save()
            report = write_reports(cfg, self.issue, self.record)


        c.info("\n" + "=" * 60)
        c.info((self.art / "summary.md").read_text(encoding="utf-8"))
        c.info(f"HTML report: {report}")
        if generate_only:
            c.info("Changed paths:")
            for path in self.record.get("changed_paths", []):
                c.info(f" {path}")
            c.info("Tests: NOT RUN")
            return 0 if self.record["status"] == "generated" else 1
        if self.record["status"] != "passed":
            c.info("Publishing skipped: the run did not pass.")
            return 1
        if publish_mode == "no":
            c.info(f"Review the changes, then run: python -m qe_agent publish {self.issue}")
            return 0
        if publish_mode == "ask" and not confirm("Post Jira comment and create GitHub PR? (y/n): "):
            c.info(f"Not published. Later: python -m qe_agent publish {self.issue}")
            return 0
        return publish(cfg, self.issue, self.provider)



def confirm(question):
    if not sys.stdin or not sys.stdin.isatty():
        c.info("(no interactive terminal - not publishing)")
        return False
    return input(question).strip().lower() in ("y", "yes")



def publish(cfg, issue, provider, force=False):
    art = cfg.artifacts(issue)
    try:
        rec = load_json(art / "run.json")
        if rec.get("generation_only") or rec.get("provider") == "mock":
            c.fail("Cannot publish generation-only or mock runs.")
            return 1
        if rec.get("status") != "passed" and not force:
            c.fail(f"Run status is '{rec.get('status')}'. Fix and re-run, or use --force.")
            return 1
        report = validate("report", art / "report.json", cfg, issue)
        files = [str(safe_repo_path(f, cfg)) for f in load_json(art / "generated_files.json")["files"]]
        if (art / "heal.json").exists():
            files += [str(safe_repo_path(ch["file"], cfg)) for ch in load_json(art / "heal.json")["changes"]]
    except ArtifactError as e:
        c.fail(f"Cannot publish: {e}")
        return 1


    pipe = Pipeline(cfg, issue, provider)
    result = {"jira": None, "github": None}
    c.step(1, 2, "Post Jira comment (publisher agent)")
    try:
        pub = pipe.stage("publisher", cfg["fixed_tiers"]["publisher"])
        result["jira"] = pub
        (c.ok if pub["comment_posted"] else c.warn)(
            "comment posted" if pub["comment_posted"] else f"comment not posted: {pub.get('error', '')}")
    except (StageFailed, ProviderError) as e:
        c.fail(str(e))


    c.step(2, 2, "Commit, push branch and create PR (Python + git + gh)")
    body = art / "pr-body.md"
    body.write_text(report["pr_body"], encoding="utf-8")
    gh = gitops.commit_push_pr(cfg, issue, files, report["pr_title"], body)
    result["github"] = gh
    for m in gh["messages"]:
        c.warn(m)
    if gh["pr_url"]:
        c.ok(f"PR: {gh['pr_url']}")
    (art / "publish-result.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    return 0