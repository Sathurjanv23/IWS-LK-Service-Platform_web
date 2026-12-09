"""Enterprise Software Composition Analysis (SCA) policy evaluator & report generator."""

from __future__ import annotations

import argparse
import datetime as dt
import importlib.metadata as importlib_metadata
import json
import pathlib
import subprocess
import sys
from typing import Any

REPO_ROOT = pathlib.Path(__file__).resolve().parents[1]
DEFAULT_EXCEPTIONS_FILE = REPO_ROOT / "docs" / "devsecops" / "security-exceptions.json"


def load_exception_register(path: pathlib.Path) -> tuple[dict[str, Any], list[str]]:
    """Load exception register and flag any expired entries immediately."""
    data = json.loads(path.read_text(encoding="utf-8"))
    today = dt.date.today()
    active_by_key: dict[str, dict[str, Any]] = {}
    expired_errors: list[str] = []

    for entry in data.get("exceptions", []):
        exp_date = dt.date.fromisoformat(entry["expires_on"])
        key = f"{entry['ecosystem']}:{entry['package']}:{entry['id']}"
        if today > exp_date:
            expired_errors.append(
                f"Expired exception {key} (expired {entry['expires_on']}, owner={entry['owner']})"
            )
        else:
            active_by_key[key] = entry

    return {"policy": data.get("policy", {}), "active": active_by_key}, expired_errors


def evaluate_sca_policy(
    pip_audit_data: dict[str, Any],
    npm_full_data: dict[str, Any],
    npm_prod_data: dict[str, Any],
    exception_path: pathlib.Path = DEFAULT_EXCEPTIONS_FILE,
) -> dict[str, Any]:
    """Evaluate Python + npm findings against time-bound security exception rules."""
    reg, expired_errors = load_exception_register(exception_path)
    active = reg["active"]
    block_npm_sevs = set(reg["policy"].get("block_npm_severities", ["critical", "high"]))

    violations: list[str] = list(expired_errors)
    approved_debt: list[dict[str, str]] = []
    python_advisories: list[dict[str, Any]] = []

    for dep in pip_audit_data.get("dependencies", []):
        pkg_name = dep.get("name", "")
        pkg_ver = dep.get("version", "")
        for vuln in dep.get("vulns", []):
            vid = vuln.get("id", "")
            key = f"pypi:{pkg_name}:{vid}"
            record = {
                "ecosystem": "pypi",
                "package": pkg_name,
                "version": pkg_ver,
                "id": vid,
                "fix_versions": vuln.get("fix_versions", []),
            }
            python_advisories.append(record)
            if key in active:
                entry = active[key]
                approval_status = entry.get(
                    "approval_status",
                    "APPROVED" if entry.get("approved_on") else "PENDING_OWNER_APPROVAL",
                )
                approved_debt.append(
                    {
                        "key": key,
                        "expires_on": entry["expires_on"],
                        "owner": entry["owner"],
                        "approval_status": approval_status,
                    }
                )
            else:
                violations.append(
                    f"Unapproved PyPI vulnerability: {pkg_name}=={pkg_ver} ({vid}, fixes={vuln.get('fix_versions')})"
                )

    def _collect_npm(audit_json: dict[str, Any], scope_label: str) -> list[dict[str, Any]]:
        found: list[dict[str, Any]] = []
        vulns = audit_json.get("vulnerabilities", {})
        if not isinstance(vulns, dict):
            return found
        for pkg, info in vulns.items():
            sev = str(info.get("severity", "unknown")).lower()
            is_direct = bool(info.get("isDirect", False))
            found.append(
                {
                    "ecosystem": "npm",
                    "scope": scope_label,
                    "package": pkg,
                    "severity": sev,
                    "is_direct": is_direct,
                }
            )
            if sev in block_npm_sevs:
                violations.append(
                    f"Blocked npm {scope_label} {sev} vulnerability in '{pkg}' (direct={is_direct})"
                )
        return found

    npm_prod_items = _collect_npm(npm_prod_data, "production")
    npm_full_items = _collect_npm(npm_full_data, "full")

    return {
        "generated_on": dt.date.today().isoformat(),
        "status": "FAIL" if violations else "PASS",
        "violations": violations,
        "approved_exceptions_applied": approved_debt,
        "summary": {
            "python_total_vulns": len(python_advisories),
            "python_unapproved_vulns": sum(1 for v in violations if "Unapproved PyPI" in v),
            "npm_prod_counts": npm_prod_data.get("metadata", {}).get("vulnerabilities", {}),
            "npm_full_counts": npm_full_data.get("metadata", {}).get("vulnerabilities", {}),
            "expired_exceptions": len(expired_errors),
        },
        "python_advisories": python_advisories,
        "npm_prod_advisories": npm_prod_items,
        "npm_full_advisories": npm_full_items,
    }


def collect_license_inventory() -> list[dict[str, str]]:
    """Collect installed Python distribution license metadata without network calls."""
    items: list[dict[str, str]] = []
    for dist in sorted(importlib_metadata.distributions(), key=lambda d: d.metadata.get("Name", "").lower()):
        name = dist.metadata.get("Name", "")
        version = dist.version
        lic = dist.metadata.get("License") or dist.metadata.get("License-Expression") or "UNKNOWN"
        items.append({"package": name, "version": version, "license": str(lic).splitlines()[0][:80]})
    return items


def render_markdown_report(result: dict[str, Any], licenses_count: int) -> str:
    summary = result["summary"]
    lines = [
        "# IWS.LK Software Composition Analysis (SCA) Report",
        "",
        f"- **Date:** {result['generated_on']}",
        f"- **Policy Gate Status:** **{result['status']}**",
        f"- **Python Advisories Found:** {summary['python_total_vulns']} (Unapproved: {summary['python_unapproved_vulns']})",
        f"- **npm Production Vulns:** {json.dumps(summary['npm_prod_counts'])}",
        f"- **npm Full (Prod + Dev/Build) Vulns:** {json.dumps(summary['npm_full_counts'])}",
        f"- **Installed Python Packages Inventoried:** {licenses_count}",
        "",
        "## Applied Time-Bound Exceptions",
        "",
    ]
    if result["approved_exceptions_applied"]:
        for ex in result["approved_exceptions_applied"]:
            status_label = ex.get("approval_status", "PENDING_OWNER_APPROVAL")
            lines.append(
                f"- `{ex['key']}` (status `{status_label}`, expires `{ex['expires_on']}`, owner: {ex['owner']})"
            )
    else:
        lines.append("- None applied.")
    lines.extend(["", "## Policy Violations", ""])
    if result["violations"]:
        for v in result["violations"]:
            lines.append(f"- {v}")
    else:
        lines.append("- Zero unapproved vulnerabilities or expired exceptions.")
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description="Run IWS.LK Python + npm SCA gate")
    parser.add_argument("--python-bin", default=sys.executable)
    parser.add_argument("--json-out", type=pathlib.Path, default=REPO_ROOT / "sca-report.json")
    parser.add_argument("--md-out", type=pathlib.Path, default=REPO_ROOT / "sca-report.md")
    args = parser.parse_args()

    pip_proc = subprocess.run(
        [args.python_bin, "-m", "pip_audit", "-f", "json"],
        cwd=REPO_ROOT / "backend",
        capture_output=True,
        text=True,
        check=False,
    )
    if pip_proc.returncode not in (0, 1) or not pip_proc.stdout.strip():
        print(f"[ERROR] pip-audit failed: {pip_proc.stderr}", file=sys.stderr)
        return 2
    pip_json = json.loads(pip_proc.stdout)

    npm_exe = "npm.cmd" if sys.platform.startswith("win") else "npm"
    npm_full_proc = subprocess.run(
        [npm_exe, "audit", "--json"],
        cwd=REPO_ROOT / "frontend",
        capture_output=True,
        text=True,
        check=False,
    )
    npm_prod_proc = subprocess.run(
        [npm_exe, "audit", "--omit=dev", "--json"],
        cwd=REPO_ROOT / "frontend",
        capture_output=True,
        text=True,
        check=False,
    )
    npm_full = json.loads(npm_full_proc.stdout)
    npm_prod = json.loads(npm_prod_proc.stdout)

    evaluation = evaluate_sca_policy(pip_json, npm_full, npm_prod)
    licenses = collect_license_inventory()
    evaluation["license_inventory_count"] = len(licenses)
    evaluation["sample_licenses"] = licenses[:25]

    args.json_out.write_text(json.dumps(evaluation, indent=2), encoding="utf-8")
    args.md_out.write_text(render_markdown_report(evaluation, len(licenses)), encoding="utf-8")

    print(render_markdown_report(evaluation, len(licenses)))
    return 0 if evaluation["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
