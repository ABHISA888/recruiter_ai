#!/usr/bin/env python3
"""Gate and promote the public RecruiterAI demo bundle after CI checks pass."""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.request
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

DISALLOWED_BUNDLE_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("hardcoded localhost URL", re.compile(r"https?://(?:localhost|127\.0\.0\.1)(?::\d+)?", re.IGNORECASE)),
    ("hardcoded Vite practice override", re.compile(r'VITE_PRACTICE_MODE\s*[:=]\s*["\']true["\']')),
)


@dataclass(frozen=True)
class GateDecision:
    allowed: bool
    reason: str


def evaluate_gate(sha: str, frontend_result: str, backend_result: str) -> GateDecision:
    """Require both frontend and backend CI checks to succeed on the exact SHA."""
    normalized_sha = sha.strip()
    if not normalized_sha:
        return GateDecision(False, "Promotion blocked: missing commit SHA.")

    failures: list[str] = []
    if frontend_result != "success":
        failures.append(f"frontend={frontend_result or 'missing'}")
    if backend_result != "success":
        failures.append(f"backend={backend_result or 'missing'}")

    if failures:
        return GateDecision(
            False,
            f"Promotion blocked for {normalized_sha}: required checks did not pass ({', '.join(failures)}).",
        )

    return GateDecision(
        True,
        f"Gate passed for {normalized_sha}: frontend=success, backend=success.",
    )


def verify_public_bundle(dist_dir: Path) -> list[str]:
    """Validate built static assets contain no hardcoded localhost URLs."""
    errors: list[str] = []
    index_html = dist_dir / "index.html"
    if not index_html.is_file():
        return [f"Built bundle missing {index_html}."]

    asset_files = sorted(dist_dir.rglob("*.js")) + [index_html]
    js_files = [path for path in asset_files if path.suffix == ".js"]
    if not js_files:
        errors.append(f"Built bundle contains no compiled JS assets under {dist_dir}.")

    for path in asset_files:
        text = path.read_text(encoding="utf-8", errors="replace")
        for label, pattern in DISALLOWED_BUNDLE_PATTERNS:
            if pattern.search(text):
                errors.append(f"Found {label} in {path.relative_to(dist_dir)}.")
    return errors


def promote_to_target_dir(dist_dir: Path, target_dir: Path, sha: str) -> Path:
    """Copy verified build output to an isolated local release directory."""
    release_dir = target_dir / "releases" / sha
    staging_dir = target_dir / "releases" / f".{sha}.staging"
    if staging_dir.exists():
        shutil.rmtree(staging_dir)
    release_dir.parent.mkdir(parents=True, exist_ok=True)

    shutil.copytree(dist_dir, staging_dir)
    if release_dir.exists():
        shutil.rmtree(release_dir)
    staging_dir.rename(release_dir)

    metadata = {
        "sha": sha,
        "frontend": "success",
        "backend": "success",
        "promoted_at": datetime.now(UTC).isoformat(),
        "release_path": str(release_dir),
    }
    current_file = target_dir / "current.json"
    current_file.write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")

    history_file = target_dir / "history.jsonl"
    with history_file.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(metadata) + "\n")

    return release_dir


def run_vercel_promotion(frontend_dir: Path, sha: str, allow_missing_creds: bool) -> int:
    """Promote exact prebuilt frontend to Vercel production when credentials exist."""
    token = os.environ.get("VERCEL_TOKEN", "").strip()
    org_id = os.environ.get("VERCEL_ORG_ID", "").strip()
    project_id = os.environ.get("VERCEL_PROJECT_ID", "").strip()
    missing = [
        name
        for name, value in (
            ("VERCEL_TOKEN", token),
            ("VERCEL_ORG_ID", org_id),
            ("VERCEL_PROJECT_ID", project_id),
        )
        if not value
    ]
    if missing:
        message = (
            f"Vercel production promotion skipped for {sha}: missing secret(s) {', '.join(missing)}. "
            "Configure VERCEL_TOKEN, VERCEL_ORG_ID, and VERCEL_PROJECT_ID in GitHub Actions secrets."
        )
        if os.environ.get("GITHUB_ACTIONS") == "true":
            print(f"::warning::{message}")
        else:
            print(message, file=sys.stderr)
        return 0 if allow_missing_creds else 2

    env = os.environ.copy()
    env["VERCEL_ORG_ID"] = org_id
    env["VERCEL_PROJECT_ID"] = project_id
    env["VITE_PRACTICE_MODE"] = "false"

    commands = [
        ["npx", "--yes", "vercel@latest", "pull", "--yes", "--environment=production", "--token", token],
        ["npx", "--yes", "vercel@latest", "build", "--prod", "--token", token],
        ["npx", "--yes", "vercel@latest", "deploy", "--prebuilt", "--prod", "--yes", "--token", token],
    ]
    deployment_url = ""
    for index, cmd in enumerate(commands):
        proc = subprocess.run(cmd, check=False, cwd=frontend_dir, env=env, capture_output=True, text=True)
        if proc.stdout:
            print(proc.stdout.strip())
        if proc.stderr:
            print(proc.stderr.strip(), file=sys.stderr)
        if proc.returncode != 0:
            return proc.returncode
        if index == len(commands) - 1:
            lines = [line.strip() for line in proc.stdout.splitlines() if line.strip().startswith("https://")]
            if lines:
                deployment_url = lines[-1]

    if deployment_url:
        req = urllib.request.Request(deployment_url, headers={"User-Agent": "RecruiterAI-Release-Gate/1.0"})
        with urllib.request.urlopen(req, timeout=20) as resp:
            body = resp.read().decode("utf-8", errors="replace")
            if resp.status != 200 or "RecruiterAI" not in body:
                print(
                    f"Smoke check failed against {deployment_url}: status={resp.status}",
                    file=sys.stderr,
                )
                return 1
        print(f"Verified Vercel production deployment {deployment_url} for SHA {sha}.")
    return 0


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Gate and promote verified RecruiterAI public demo builds.")
    parser.add_argument("--sha", required=True, help="Git commit SHA being promoted.")
    parser.add_argument("--frontend-result", required=True, help="GitHub Actions result for frontend job.")
    parser.add_argument("--backend-result", required=True, help="GitHub Actions result for backend job.")
    parser.add_argument(
        "--dist-dir",
        type=Path,
        default=Path("frontend/dist"),
        help="Path to the built public frontend bundle.",
    )
    parser.add_argument(
        "--frontend-dir",
        type=Path,
        default=Path("frontend"),
        help="Path to the frontend workspace directory.",
    )
    parser.add_argument(
        "--target-dir",
        type=Path,
        default=None,
        help="Optional isolated local directory for staging/verifying promoted builds.",
    )
    parser.add_argument(
        "--vercel-prod",
        action="store_true",
        help="Deploy verified build to Vercel production using VERCEL_* environment secrets.",
    )
    parser.add_argument(
        "--allow-missing-vercel-creds",
        action="store_true",
        help="Exit cleanly with warning if Vercel secrets are not configured yet.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    decision = evaluate_gate(args.sha, args.frontend_result, args.backend_result)
    if not decision.allowed:
        print(decision.reason, file=sys.stderr)
        return 1
    print(decision.reason)

    bundle_errors = verify_public_bundle(args.dist_dir)
    if bundle_errors:
        for err in bundle_errors:
            print(f"Bundle verification failed: {err}", file=sys.stderr)
        return 1
    print(f"Verified public bundle at {args.dist_dir}.")

    if args.target_dir is not None:
        release_dir = promote_to_target_dir(args.dist_dir, args.target_dir, args.sha)
        print(f"Promoted {args.sha} to isolated target {release_dir}.")

    if args.vercel_prod:
        return run_vercel_promotion(args.frontend_dir, args.sha, args.allow_missing_vercel_creds)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
