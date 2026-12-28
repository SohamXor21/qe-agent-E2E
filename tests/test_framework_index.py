from qe_agent.framework_index import build_index


def test_scan_demo_framework(demo_cfg):
    idx = build_index(demo_cfg)
    assert "the user opens the {string} page" in idx["existing_steps"]
    assert "LoginPage" in idx["page_objects"]
    assert idx["build_tool"] == "maven" and idx["uses_playwright"] and idx["uses_cucumber"]
    assert any(r.endswith("RunCucumberTest.java") for r in idx["runners"])
