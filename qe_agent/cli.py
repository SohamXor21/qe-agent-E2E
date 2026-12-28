"""qe-agent command line: run | publish | status | doctor | sync-agents | index"""
import argparse
import json
import sys


from . import __version__
from . import console as c
from .config import PROJECT_ROOT, check_issue, load_config
from .envfile import load_env
from .router import TIERS



def main(argv=None):
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8", errors="replace")
        except (AttributeError, ValueError):
            pass
    p = argparse.ArgumentParser(prog="qe-agent", description="QE Automation Agent System")
    p.add_argument("--config", help="path to qe_config.json (default: project root or QE_CONFIG)")
    p.add_argument("--version", action="version", version=__version__)
    sub = p.add_subparsers(dest="cmd", required=True)


    r = sub.add_parser("run", help="run the pipeline for a Jira issue")
    r.add_argument("issue")
    r.add_argument("--provider", choices=["kiro", "copilot", "mock"])
    r.add_argument("--tier", choices=TIERS, help="force a tier instead of the router")
    r.add_argument("--generate-only", action="store_true",
                   help="generate and validate tests without running or publishing them")
    g = r.add_mutually_exclusive_group()
    g.add_argument("--yes", action="store_true", help="publish without asking (only if tests pass)")
    g.add_argument("--no-publish", action="store_true", help="never publish in this run")


    bm = r.add_mutually_exclusive_group()
    bm.add_argument("--headed", action="store_true", help="run tests with a visible browser")
    bm.add_argument("--headless", action="store_true", help="run tests without a visible browser")
    
    pb = sub.add_parser("publish", help="post Jira comment + push branch + create PR for a passed run")
    pb.add_argument("issue")
    pb.add_argument("--provider", choices=["kiro", "copilot", "mock"])
    pb.add_argument("--force", action="store_true")


    st = sub.add_parser("status", help="show the summary of the last run")
    st.add_argument("issue")


    d = sub.add_parser("doctor", help="check tools, config and credentials")
    d.add_argument("--provider", choices=["kiro", "copilot", "mock"])


    sub.add_parser("sync-agents", help="regenerate .kiro/agents and .github/agents from prompts/")
    sub.add_parser("index", help="rebuild the framework index (0 tokens)")


    args = p.parse_args(argv)
    try:
        cfg = load_config(args.config)
    except (FileNotFoundError, json.JSONDecodeError) as e:
        c.fail(str(e))
        return 2
    load_env(cfg.root / ".env")


    try:
        if args.cmd in ("run", "publish", "status"):
            args.issue = check_issue(args.issue)
    except ValueError as e:
        c.fail(str(e))
        return 2


    if args.cmd == "doctor":
        from .doctor import run_doctor
        return run_doctor(cfg, args.provider)


    if args.cmd == "sync-agents":
        from .agentgen import generate
        names = generate(cfg, cfg.root, PROJECT_ROOT / "prompts")
        c.ok(f"generated {len(names)} agents for Kiro (.kiro/agents) and Copilot (.github/agents)")
        return 0


    if args.cmd == "index":
        from .framework_index import build_index, save_index
        try:
            idx = build_index(cfg)
        except FileNotFoundError as e:
            c.fail(str(e))
            return 1
        save_index(cfg, idx)
        c.ok(f"{len(idx['existing_steps'])} steps, {len(idx['page_objects'])} page objects, "
             f"{len(idx['feature_files'])} feature files -> artifacts/_framework/framework-index.json")
        return 0


    if args.cmd == "status":
        s = cfg.artifacts(args.issue) / "summary.md"
        if not s.exists():
            c.fail(f"No run found for {args.issue}")
            return 1
        c.info(s.read_text(encoding="utf-8"))
        return 0


    from .orchestrator import Pipeline, publish
    from .providers import ProviderError, get_provider
    try:
        provider = get_provider(args.provider, cfg)
    except ProviderError as e:
        c.fail(str(e))
        return 2


    if args.cmd == "run":
        mode = "yes" if args.yes else "no" if args.no_publish else "ask"
        browser_mode = "headed" if args.headed else "headless" if args.headless else None
        return Pipeline(cfg, args.issue, provider).run(
            forced_tier=args.tier, publish_mode=mode, generate_only=args.generate_only,
            browser_mode=browser_mode)
    if args.cmd == "publish":
        return publish(cfg, args.issue, provider, force=args.force)
    return 0



if __name__ == "__main__":
    sys.exit(main())