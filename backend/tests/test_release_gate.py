"""Tests for the CI-gated public demo promotion script."""

from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
PROMOTE_SCRIPT_PATH = REPO_ROOT / ".github" / "scripts" / "promote_demo.py"


def _load_promote_module():
    spec = importlib.util.spec_from_file_location("promote_demo", PROMOTE_SCRIPT_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["promote_demo"] = module
    spec.loader.exec_module(module)
    return module


def _write_clean_bundle(dist_dir: Path) -> None:
    assets_dir = dist_dir / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)
    (dist_dir / "index.html").write_text("<!doctype html><title>RecruiterAI</title>", encoding="utf-8")
    (assets_dir / "index-demo.js").write_text("console.log('RecruiterAI scripted sample');", encoding="utf-8")


def test_gate_blocks_failed_backend_without_touching_target(tmp_path: Path) -> None:
    promote_demo = _load_promote_module()
    dist_dir = tmp_path / "dist"
    target_dir = tmp_path / "isolated-target"
    _write_clean_bundle(dist_dir)

    exit_code = promote_demo.main(
        [
            "--sha",
            "deadbeef1234",
            "--frontend-result",
            "success",
            "--backend-result",
            "failure",
            "--dist-dir",
            str(dist_dir),
            "--target-dir",
            str(target_dir),
        ]
    )

    assert exit_code == 1
    assert not target_dir.exists()


def test_gate_blocks_failed_frontend_without_touching_target(tmp_path: Path) -> None:
    promote_demo = _load_promote_module()
    dist_dir = tmp_path / "dist"
    target_dir = tmp_path / "isolated-target"
    _write_clean_bundle(dist_dir)

    exit_code = promote_demo.main(
        [
            "--sha",
            "deadbeef1234",
            "--frontend-result",
            "cancelled",
            "--backend-result",
            "success",
            "--dist-dir",
            str(dist_dir),
            "--target-dir",
            str(target_dir),
        ]
    )

    assert exit_code == 1
    assert not target_dir.exists()


def test_gate_promotes_passing_commit_to_isolated_target(tmp_path: Path) -> None:
    promote_demo = _load_promote_module()
    dist_dir = tmp_path / "dist"
    target_dir = tmp_path / "isolated-target"
    _write_clean_bundle(dist_dir)

    exit_code = promote_demo.main(
        [
            "--sha",
            "4c476685cb0f",
            "--frontend-result",
            "success",
            "--backend-result",
            "success",
            "--dist-dir",
            str(dist_dir),
            "--target-dir",
            str(target_dir),
        ]
    )

    assert exit_code == 0
    current = json.loads((target_dir / "current.json").read_text(encoding="utf-8"))
    assert current["sha"] == "4c476685cb0f"
    assert current["frontend"] == "success"
    assert current["backend"] == "success"
    assert (target_dir / "releases" / "4c476685cb0f" / "index.html").is_file()


def test_gate_blocks_hardcoded_localhost_url_in_bundle(tmp_path: Path) -> None:
    promote_demo = _load_promote_module()
    dist_dir = tmp_path / "dist"
    target_dir = tmp_path / "isolated-target"
    _write_clean_bundle(dist_dir)
    (dist_dir / "assets" / "index-demo.js").write_text(
        'fetch("http://127.0.0.1:8001/api/resumes")',
        encoding="utf-8",
    )

    exit_code = promote_demo.main(
        [
            "--sha",
            "badbundle123",
            "--frontend-result",
            "success",
            "--backend-result",
            "success",
            "--dist-dir",
            str(dist_dir),
            "--target-dir",
            str(target_dir),
        ]
    )

    assert exit_code == 1
    assert not target_dir.exists()
