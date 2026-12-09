"""Enterprise secret scanning wrapper and synthetic true-positive validator."""

from __future__ import annotations

import argparse
import json
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
from typing import Iterable

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]

# Dynamically constructed signature patterns avoid storing literal prefixes cleanly
_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("google-oauth-client-secret", re.compile(r"GOCSPX" + r"[-][A-Za-z0-9_\-]{12,}")),
    ("aws-access-key-id", re.compile(r"(?<![A-Z0-9])AKIA" + r"[0-9A-Z]{16}(?![A-Z0-9])")),
    (
        "private-key-header",
        re.compile(r"-----BEGIN " + r"(?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    ),
    ("github-pat", re.compile(r"(?<![A-Za-z0-9_])ghp" + r"_[A-Za-z0-9]{20,}")),
]

_ALLOWLIST_SUBSTRINGS = (
    "test-secret-key-that-is-at-least-64-characters-long-for-ci-testing-purposes",
    "test-pepper-key-that-is-at-least-64-characters-long-for-ci-testing",
    "test-only-secret-key-that-is-long-and-safe",
    "test-google-client-secret-placeholder",
    "***REDACTED***",
)

_SKIP_DIR_NAMES = {".git", ".venv", "venv", "node_modules", "__pycache__", "dist"}


def scan_text(text: str, rel_path: str) -> list[dict[str, str | int]]:
    """Scan text line-by-line and return redacted finding descriptors."""
    findings: list[dict[str, str | int]] = []
    for line_no, line in enumerate(text.splitlines(), start=1):
        if any(allowed in line for allowed in _ALLOWLIST_SUBSTRINGS):
            continue
        for rule_id, pattern in _PATTERNS:
            if pattern.search(line):
                findings.append(
                    {
                        "file": rel_path,
                        "line": line_no,
                        "rule": rule_id,
                        "match": "***REDACTED***",
                    }
                )
    return findings


def scan_directory(target_dir: pathlib.Path) -> list[dict[str, str | int]]:
    """Walk target_dir safely skipping local tool caches and return redacted findings."""
    findings: list[dict[str, str | int]] = []
    for path in _iter_scannable_files(target_dir):
        rel = path.relative_to(target_dir).as_posix()
        try:
            content = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        findings.extend(scan_text(content, rel))
    return findings


def _iter_scannable_files(root: pathlib.Path) -> Iterable[pathlib.Path]:
    for item in root.rglob("*"):
        if not item.is_file():
            continue
        if any(part in _SKIP_DIR_NAMES for part in item.relative_to(root).parts):
            continue
        if item.suffix.lower() in {".joblib", ".png", ".jpg", ".jpeg", ".gif", ".ico", ".woff2"}:
            continue
        yield item


def run_gitleaks_dir(target_dir: pathlib.Path, config_path: pathlib.Path | None = None) -> tuple[bool, list[dict]]:
    """Run Gitleaks directory scan when binary is available on PATH."""
    gitleaks_bin = shutil.which("gitleaks")
    if not gitleaks_bin:
        return False, []
    with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as report_file:
        report_path = pathlib.Path(report_file.name)
    try:
        cmd = [
            gitleaks_bin,
            "dir",
            str(target_dir),
            "--redact",
            "--no-banner",
            "--exit-code",
            "1",
            "--report-format",
            "json",
            "--report-path",
            str(report_path),
        ]
        if config_path and config_path.exists():
            cmd.extend(["--config", str(config_path)])
        proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
        data = []
        if report_path.exists() and report_path.read_text(encoding="utf-8").strip():
            data = json.loads(report_path.read_text(encoding="utf-8"))
        if proc.returncode not in (0, 1):
            raise RuntimeError(f"Gitleaks execution error: {proc.stderr.strip()}")
        return True, data
    finally:
        report_path.unlink(missing_ok=True)


def run_self_test() -> int:
    """Verify scanner detects synthetic secrets while allowing deterministic placeholders."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp_root = pathlib.Path(tmp)
        synthetic_google = "GOCSPX" + "-SyntheticTestFixture9876543210AB"
        synthetic_aws = "AKIA" + "IOSFODNN7EXAMPLE"
        bad_file = tmp_root / "leaky_sample.env"
        bad_file.write_text(
            f"GOOGLE_CLIENT_SECRET={synthetic_google}\nAWS_KEY={synthetic_aws}\n",
            encoding="utf-8",
        )
        good_file = tmp_root / "safe_fixture.env"
        good_file.write_text(
            "SECRET_KEY=test-secret-key-that-is-at-least-64-characters-long-for-ci-testing-purposes\n"
            "GOOGLE_CLIENT_SECRET=test-google-client-secret-placeholder\n",
            encoding="utf-8",
        )

        bad_findings = scan_text(bad_file.read_text(encoding="utf-8"), "leaky_sample.env")
        good_findings = scan_text(good_file.read_text(encoding="utf-8"), "safe_fixture.env")

        if len(bad_findings) < 2:
            print("[FAIL] Synthetic true-positive secret fixture was not detected.", file=sys.stderr)
            return 1
        if any(synthetic_google in json.dumps(bad_findings) or synthetic_aws in json.dumps(bad_findings) for _ in [0]):
            print("[FAIL] Secret finding output was not redacted.", file=sys.stderr)
            return 1
        if good_findings:
            print(f"[FAIL] Safe placeholder fixture triggered false positive: {good_findings}", file=sys.stderr)
            return 1

        used_gl, gl_findings = run_gitleaks_dir(tmp_root, REPO_ROOT / ".gitleaks.toml")
        if used_gl and not gl_findings:
            print("[FAIL] Gitleaks CLI missed synthetic true-positive fixture.", file=sys.stderr)
            return 1

        gl_note = " (verified with gitleaks CLI + pattern engine)" if used_gl else " (verified with pattern engine)"
        print(f"[PASS] Secret scanner self-test passed{gl_note}.")
        return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="IWS.LK Enterprise Secret Scanner")
    parser.add_argument("--self-test", action="store_true", help="Run synthetic true-positive/false-positive checks")
    parser.add_argument("--target", type=pathlib.Path, default=REPO_ROOT, help="Directory to scan")
    args = parser.parse_args()

    if args.self_test:
        return run_self_test()

    findings = scan_directory(args.target)
    if findings:
        print(json.dumps({"status": "FAIL", "finding_count": len(findings), "findings": findings}, indent=2))
        return 1

    print("[PASS] Zero tracked secret patterns detected (redacted scan).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
