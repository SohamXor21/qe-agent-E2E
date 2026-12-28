import json

import pytest

from qe_agent.validator import ArtifactError, host_allowed, validate


def write(p, data):
    p.write_text(json.dumps(data), encoding="utf-8")
    return p


def test_requirements_key_must_match(demo_cfg, tmp_path):
    p = write(tmp_path / "r.json", {"key": "OTHER-1", "summary": "", "acceptance_criteria": [],
                                    "test_scenarios": [{"name": "a", "steps": ["Given x"]}], "pages": []})
    with pytest.raises(ArtifactError):
        validate("requirements", p, demo_cfg, "DEMO-1")


def test_generated_file_outside_allowed_dirs_rejected(demo_cfg, tmp_path):
    p = write(tmp_path / "g.json", {"files": ["pom.xml"]})
    with pytest.raises(ArtifactError, match="outside"):
        validate("generated_files", p, demo_cfg, "DEMO-1")


def test_locator_url_must_be_qa(demo_cfg, tmp_path):
    p = write(tmp_path / "l.json", {"pages": [{"name": "Login", "url": "https://prod.client.com/login", "elements": []}]})
    with pytest.raises(ArtifactError, match="allow-list"):
        validate("locators", p, demo_cfg, "DEMO-1")


def test_host_allowed():
    assert host_allowed("http://localhost:3000/x", ["localhost"])
    assert host_allowed("https://app.qa.example.com", ["qa.example.com"])
    assert not host_allowed("https://evil-qa.example.com.attacker.io", ["qa.example.com"])
