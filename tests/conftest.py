import json
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from qe_agent.config import load_config  # noqa: E402


@pytest.fixture
def demo_cfg(tmp_path, monkeypatch):
    """Isolated copy of the offline demo: mock provider + fake runner in a temp folder."""
    shutil.copytree(ROOT / "samples", tmp_path / "samples")
    shutil.copytree(ROOT / "prompts", tmp_path / "prompts")
    cfg_path = tmp_path / "qe_config.json"
    cfg_path.write_text(json.dumps({
        "provider": "mock",
        "framework_repo": "samples/demo-framework",
        "test_command": "{python} ../fake_test_runner.py --issue {issue}",
        "git": {"enabled": False},
    }), encoding="utf-8")
    monkeypatch.delenv("QE_DEMO_FAIL_ONCE", raising=False)
    monkeypatch.delenv("QA_BASE_URL", raising=False)
    return load_config(cfg_path)
