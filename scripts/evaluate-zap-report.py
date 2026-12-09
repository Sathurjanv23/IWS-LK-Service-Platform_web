"""Evaluate OWASP ZAP DAST JSON reports against enterprise risk policy."""

from __future__ import annotations

import argparse
import json
import pathlib
import sys
from typing import Any


def evaluate_zap_reports(report_paths: list[pathlib.Path]) -> dict[str, Any]:
    """Summarize alerts by risk level and block on High (riskcode >= 3) findings."""
    counts = {"High": 0, "Medium": 0, "Low": 0, "Informational": 0}
    high_alerts: list[dict[str, str]] = []

    for path in report_paths:
        if not path.exists():
            continue
        data = json.loads(path.read_text(encoding="utf-8"))
        for site in data.get("site", []):
            for alert in site.get("alerts", []):
                risk_desc = str(alert.get("riskdesc", "")).split(" ", 1)[0]
                risk_code = int(alert.get("riskcode", 0) or 0)
                if risk_code >= 3 or risk_desc == "High":
                    counts["High"] += 1
                    high_alerts.append(
                        {
                            "file": path.name,
                            "pluginid": str(alert.get("pluginid", "")),
                            "name": str(alert.get("name", "Unknown")),
                            "risk": str(alert.get("riskdesc", "High")),
                        }
                    )
                elif risk_code == 2 or risk_desc == "Medium":
                    counts["Medium"] += 1
                elif risk_code == 1 or risk_desc == "Low":
                    counts["Low"] += 1
                else:
                    counts["Informational"] += 1

    return {
        "status": "FAIL" if high_alerts else "PASS",
        "counts": counts,
        "high_alerts": high_alerts,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Evaluate OWASP ZAP JSON reports")
    parser.add_argument("reports", nargs="+", type=pathlib.Path)
    args = parser.parse_args()

    result = evaluate_zap_reports(args.reports)
    print(json.dumps(result, indent=2))
    return 0 if result["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
