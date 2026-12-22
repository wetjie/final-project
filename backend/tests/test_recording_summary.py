"""docs/app-issues.md U22: the walk list says why a walk has no result, so the app need not call every such walk
"Too short". Analyser results here are SIMULATED test values."""
from __future__ import annotations

from datetime import timedelta

from conftest import fake_result, video_upload

from app.api.device import expire_stale_device_sessions
from app.extensions import db
from app.models import MonitoringSession, utcnow


def listed(client, user, elderly):
    return client.get(f"/api/v1/elderly/{elderly['id']}/recordings", headers=user["h"]).get_json()["data"]


def test_a_failed_quality_check_lists_its_first_issue(client, user, elderly, analyzer):
    analyzer.result = fake_result(passed=False)                         # issue: too_dark, "Too dark."
    client.post(f"/api/v1/elderly/{elderly['id']}/recordings", data=video_upload(), headers=user["h"])
    w = listed(client, user, elderly)[0]
    assert w["status"] == "done" and w["quality_passed"] is False
    assert w["quality_issue"] == {"code": "too_dark", "message": "Too dark."} and w["error_code"] is None


def test_a_passed_walk_lists_no_issue(client, user, elderly, analyzer):
    client.post(f"/api/v1/elderly/{elderly['id']}/recordings", data=video_upload(), headers=user["h"])
    w = listed(client, user, elderly)[0]
    assert w["quality_passed"] is True and w["quality_issue"] is None and w["error_code"] is None


def test_an_upload_that_never_finished_lists_its_error_code(client, user, elderly, analyzer):
    s = MonitoringSession(elderly_id=elderly["id"], origin="device", status="receiving",
                          created_at=utcnow() - timedelta(hours=1))
    db.session.add(s)
    db.session.commit()
    expire_stale_device_sessions()
    w = listed(client, user, elderly)[0]
    assert w["status"] == "failed" and w["error_code"] == "upload_incomplete" and w["quality_issue"] is None
