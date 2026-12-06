"""Check container scan policy with synthetic reports, without Docker."""

import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.skipif(shutil.which("jq") is None, reason="jq required for policy")
@pytest.mark.parametrize(
    ("severity", "fixed", "expected"),
    [
        ("HIGH", "2.0", 1),
        ("HIGH", "", 0),
        ("CRITICAL", "", 1),
        ("MEDIUM", "2.0", 0),
    ],
)
def test_container_security_policy(tmp_path, severity, fixed, expected):
    report = tmp_path / "report.json"
    report.write_text(
        json.dumps(
            {
                "Results": [
                    {
                        "Target": "synthetic",
                        "Vulnerabilities": [
                            {
                                "VulnerabilityID": "TEST",
                                "Severity": severity,
                                "FixedVersion": fixed,
                            }
                        ],
                    }
                ]
            }
        )
    )
    result = subprocess.run(
        ["bash", str(ROOT / "scripts/check_container_scan.sh"), str(report)],
        capture_output=True,
        text=True,
    )
    assert result.returncode == expected
    assert "HIGH" in result.stdout or severity != "HIGH"


@pytest.mark.skipif(shutil.which("jq") is None, reason="jq required for policy")
def test_empty_scan_does_not_pass(tmp_path):
    report = tmp_path / "report.json"
    report.write_text('{"Results": []}')
    result = subprocess.run(
        ["bash", str(ROOT / "scripts/check_container_scan.sh"), str(report)],
        capture_output=True,
        text=True,
    )
    assert result.returncode != 0
