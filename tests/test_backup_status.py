import json
import runpy
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import Mock

import pytest


SCRIPT = Path(__file__).resolve().parents[1] / "deploy/k3s/backup-status.py"
NOW = datetime(2026, 11, 28, 10, tzinfo=timezone.utc)


def cronjob(success=None, suspended=False):
    return {
        "metadata": {"uid": "backup-cron"},
        "spec": {"suspend": suspended},
        "status": {"lastSuccessfulTime": success.isoformat() if success else None},
    }


def job(owner, stamp, condition="Failed", status="True"):
    return {
        "metadata": {"ownerReferences": [{"uid": owner}]},
        "status": {
            "conditions": [
                {
                    "type": condition,
                    "status": status,
                    "lastTransitionTime": stamp.isoformat(),
                }
            ]
        },
    }


@pytest.mark.parametrize(
    ("success_hours_ago", "failure_hours_ago", "suspended", "expected"),
    [
        (None, None, False, "missing"),
        (25, None, False, "stale"),
        (24, None, False, "ok"),
        (2, 1, False, "failed"),
        (1, 2, False, "ok"),
        (None, 1, False, "failed"),
        (None, 1, True, "suspended"),
    ],
)
def test_backup_status_uses_latest_result_from_the_scheduled_job(
    success_hours_ago, failure_hours_ago, suspended, expected
):
    check = runpy.run_path(str(SCRIPT))["backup_status"]
    success = (
        NOW - timedelta(hours=success_hours_ago)
        if success_hours_ago is not None
        else None
    )
    failure = (
        NOW - timedelta(hours=failure_hours_ago)
        if failure_hours_ago is not None
        else None
    )
    jobs = [
        job("unrelated", NOW),
        job("backup-cron", NOW, condition="Complete"),
        job("backup-cron", NOW, status="False"),
    ]
    if failure:
        jobs.extend(
            [
                job("backup-cron", failure - timedelta(hours=1)),
                job("backup-cron", failure),
            ]
        )

    result = check(cronjob(success, suspended), jobs, NOW, 24)
    assert result["status"] == expected
    assert result["last_success_at"] == (success.isoformat() if success else None)
    assert result["last_failure_at"] == (failure.isoformat() if failure else None)


@pytest.mark.parametrize("available", [True, False])
def test_backup_cli_reports_status_and_never_needs_a_real_cluster(
    monkeypatch, capsys, available
):
    outputs = [
        json.dumps(cronjob(datetime.now(timezone.utc))).encode(),
        json.dumps({"items": []}).encode(),
    ]
    kubectl = Mock(
        side_effect=outputs
        if available
        else subprocess.CalledProcessError(1, "kubectl")
    )
    monkeypatch.setattr(subprocess, "check_output", kubectl)
    monkeypatch.setattr(sys, "argv", [str(SCRIPT), "test-context", "24"])

    with pytest.raises(SystemExit) as result:
        runpy.run_path(str(SCRIPT), run_name="__main__")

    assert result.value.code == (0 if available else 1)
    assert json.loads(capsys.readouterr().out)["status"] == (
        "ok" if available else "unavailable"
    )
    assert kubectl.call_args_list[0].args[0][:3] == [
        "kubectl",
        "--context",
        "test-context",
    ]
