import json

from qe_agent.agentgen import generate
from qe_agent.cli import main
from qe_agent import orchestrator
from qe_agent.orchestrator import Pipeline
from qe_agent.providers import get_provider


def test_full_run_passes(demo_cfg):
    code = Pipeline(demo_cfg, "DEMO-1", get_provider("mock", demo_cfg)).run(publish_mode="no")
    assert code == 0
    art = demo_cfg.artifacts("DEMO-1")
    run = json.loads((art / "run.json").read_text())
    assert run["status"] == "passed" and run["tier"] == "standard"
    assert run["tests"][-1]["tests"] == 3
    assert (demo_cfg.reports("DEMO-1") / "report.html").exists()
    feature = demo_cfg.fdir("features") / "demo-1.feature"
    assert "@DEMO-1" in feature.read_text()
    steps = (demo_cfg.fdir("steps") / "Demo1Steps.java").read_text()
    assert "the user opens the {string} page" not in steps          # reused, not duplicated
    assert "the user logs in as {string} with password {string}" in steps


def test_healing_loop(demo_cfg, monkeypatch):
    monkeypatch.setenv("QE_DEMO_FAIL_ONCE", "1")
    code = Pipeline(demo_cfg, "DEMO-1", get_provider("mock", demo_cfg)).run(publish_mode="no")
    run = json.loads((demo_cfg.artifacts("DEMO-1") / "run.json").read_text())
    assert code == 0 and run["status"] == "passed"
    assert len(run["tests"]) == 2 and not run["tests"][0]["passed"]
    assert any(s["stage"] == "healer" and s["tier"] == "standard" for s in run["stages"])


def test_generate_only_skips_tests_and_publishing(demo_cfg, monkeypatch):
    def unexpected(*args, **kwargs):
        raise AssertionError("generation-only run invoked tests or publishing")

    monkeypatch.setattr(orchestrator, "run_tests", unexpected)
    monkeypatch.setattr(orchestrator, "publish", unexpected)
    code = main(["--config", str(demo_cfg.path), "run", "DEMO-1", "--provider", "mock",
                 "--generate-only", "--no-publish"])

    run = json.loads((demo_cfg.artifacts("DEMO-1") / "run.json").read_text())
    summary = (demo_cfg.artifacts("DEMO-1") / "summary.md").read_text()
    assert code == 0 and run["status"] == "generated"
    assert run["generation_only"] is True and run["tests"] == []
    assert run["changed_paths"]
    assert "Tests: NOT RUN" in summary


def test_publish_rejects_generation_only_and_mock_runs(demo_cfg):
    art = demo_cfg.artifacts("DEMO-1")
    art.mkdir(parents=True, exist_ok=True)
    for record in (
        {"provider": "copilot", "generation_only": True, "status": "generated"},
        {"provider": "mock", "generation_only": False, "status": "passed"},
    ):
        (art / "run.json").write_text(json.dumps(record), encoding="utf-8")
        assert orchestrator.publish(demo_cfg, "DEMO-1", get_provider("mock", demo_cfg)) == 1


def test_cli_and_agent_generation(demo_cfg):
    assert main(["--config", str(demo_cfg.path), "run", "demo-1", "--provider", "mock", "--no-publish"]) == 0
    assert main(["--config", str(demo_cfg.path), "status", "DEMO-1"]) == 0
    assert main(["--config", str(demo_cfg.path), "run", "not a key"]) == 2
    names = generate(demo_cfg, demo_cfg.root, demo_cfg.root / "prompts")
    assert "qe-automation-heavy" in names and "qe-orchestrator" in names
    k = json.loads((demo_cfg.root / ".kiro/agents/qe-requirement.json").read_text())
    assert "@atlassian" in k["tools"] and k["includeMcpJson"] is True
    orchestrator_k = (demo_cfg.root / ".kiro/agents/qe-orchestrator.json").read_text()
    assert "--generate-only --no-publish" in orchestrator_k
    md = (demo_cfg.root / ".github/agents/qe-orchestrator.agent.md").read_text()
    assert md.startswith("---\nname: qe-orchestrator") and "--provider copilot" in md
    assert "--generate-only --no-publish" in md
