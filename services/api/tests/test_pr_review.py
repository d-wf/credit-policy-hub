import importlib.util
import sys
from pathlib import Path
from types import ModuleType


def _load_pr_review() -> ModuleType:
    script_path = Path(__file__).resolve().parents[3] / ".github" / "scripts" / "pr_review.py"
    spec = importlib.util.spec_from_file_location("pr_review", script_path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["pr_review"] = module
    spec.loader.exec_module(module)
    return module


def test_blocks_sql_fstring_and_private_key() -> None:
    pr_review = _load_pr_review()
    diff = """+++ b/services/api/app/retrieval/store.py
+query = f"SELECT * FROM policy_chunks WHERE doc_id = '{doc_id}'"
+key = "-----BEGIN PRIVATE KEY-----"
"""
    findings, _, _ = pr_review.analyze_diff(diff)
    severities = [f.severity for f in findings]

    assert severities.count("block") == 2


def test_warns_when_app_changes_without_tests() -> None:
    pr_review = _load_pr_review()
    diff = """+++ b/services/api/app/api/health.py
+status = "ok"
"""
    findings, _, _ = pr_review.analyze_diff(diff)

    assert any(f.severity == "warn" and f.file_path == "tests/" for f in findings)
