"""Upload -> analysis -> stored results, privacy deletion, failures and retries."""
import os

from app.analysis import process, requeue_unfinished
from app.extensions import db
from app.models import GaitMetric, MonitoringSession
from conftest import fake_result, video_upload


def upload(client, user, elderly, **kw):
    return client.post(f"/api/v1/elderly/{elderly['id']}/recordings", data=video_upload(**kw), headers=user["h"])


def test_upload_is_analysed_and_stored(client, user, elderly, analyzer, app):
    r = upload(client, user, elderly)
    assert r.status_code == 202
    rec = r.get_json()["data"]
    assert rec["status"] == "done" and rec["quality_passed"] is True and rec["origin"] == "simulated"
    d = client.get(f"/api/v1/recordings/{rec['id']}", headers=user["h"]).get_json()["data"]
    a = d["analysis"]
    assert a["metrics"]["cadence"] == {"value": 104.5, "unit": "steps/min", "status": "measured", "note": None,
                                     "interval": None}
    assert a["metrics"]["stride_length"]["status"] == "unavailable" and a["metrics"]["stride_length"]["value"] is None
    assert a["cycles_detected"] == 12 and a["warnings"] == ["test warning"]
    # no validated rules yet: never "normal", never a risk score
    assert a["assessment"]["outcome"] == "not_assessed" and a["assessment"]["model_score"] is None
    assert "does not diagnose" in a["assessment"]["disclaimer"]
    # privacy: video deleted after analysis (FRAME_RETENTION_HOURS=0)
    assert d["video"]["stored"] is False and d["video"]["deleted_at"] is not None
    assert os.listdir(app.config["UPLOAD_DIR"]) == []
    assert d["video"]["width"] == 640 and d["video"]["original_filename"] == "walk.mp4"


def test_failed_quality_is_stored_without_measurements(client, user, elderly, analyzer):
    analyzer.result = fake_result(passed=False)
    rec = upload(client, user, elderly).get_json()["data"]
    a = client.get(f"/api/v1/recordings/{rec['id']}", headers=user["h"]).get_json()["data"]["analysis"]
    assert a["quality"]["passed"] is False and a["quality"]["issues"][0]["code"] == "too_dark"
    assert all(m["status"] == "unavailable" for m in a["metrics"].values())
    assert "too_dark" in a["assessment"]["reasons"][0]


def test_upload_validation(client, user, elderly, analyzer):
    url = f"/api/v1/elderly/{elderly['id']}/recordings"
    r = client.post(url, data={}, headers=user["h"])
    assert r.status_code == 422 and "video" in r.get_json()["error"]["details"]
    assert client.post(url, data=video_upload(name="notes.txt"), headers=user["h"]).status_code == 422
    r = client.post(url, data=video_upload(origin="device"), headers=user["h"])     # devices upload in M7
    assert r.status_code == 422 and "origin" in r.get_json()["error"]["details"]
    assert analyzer.calls == 0


def test_engine_failure_is_recorded_and_retry_rules(client, user, elderly, analyzer, app):
    analyzer.error = FileNotFoundError("Pose model not found")
    rec = upload(client, user, elderly).get_json()["data"]
    d = client.get(f"/api/v1/recordings/{rec['id']}", headers=user["h"]).get_json()["data"]
    assert d["status"] == "failed" and d["error"]["code"] == "engine_unavailable"
    # video was deleted with retention 0, so a retry is refused with a clear reason
    r = client.post(f"/api/v1/recordings/{rec['id']}/retry", headers=user["h"])
    assert r.status_code == 409 and "upload it again" in r.get_json()["error"]["message"]


def test_retry_works_when_video_is_kept(client, user, elderly, analyzer, app):
    app.config["FRAME_RETENTION_HOURS"] = 24
    analyzer.error = RuntimeError("boom")
    rec = upload(client, user, elderly).get_json()["data"]
    assert rec["status"] == "failed"
    analyzer.error = None
    r = client.post(f"/api/v1/recordings/{rec['id']}/retry", headers=user["h"])
    assert r.status_code == 202 and r.get_json()["data"]["status"] == "done"
    assert len(os.listdir(app.config["UPLOAD_DIR"])) == 1          # kept for 24 h
    assert client.post(f"/api/v1/recordings/{rec['id']}/retry", headers=user["h"]).status_code == 409


def test_list_pagination_filter_and_delete(client, user, elderly, analyzer):
    for _ in range(3):
        upload(client, user, elderly)
    analyzer.error = RuntimeError("boom")
    upload(client, user, elderly)
    url = f"/api/v1/elderly/{elderly['id']}/recordings"
    body = client.get(url + "?limit=2", headers=user["h"]).get_json()
    assert len(body["data"]) == 2 and body["meta"]["total"] == 4
    assert client.get(url + "?status=failed", headers=user["h"]).get_json()["meta"]["total"] == 1
    assert client.get(url + "?status=weird", headers=user["h"]).status_code == 422
    assert client.get(url + "?limit=0", headers=user["h"]).status_code == 422
    rid = body["data"][0]["id"]
    assert client.delete(f"/api/v1/recordings/{rid}", headers=user["h"]).status_code == 200
    assert client.get(f"/api/v1/recordings/{rid}", headers=user["h"]).status_code == 404
    assert GaitMetric.query.join(GaitMetric.analysis).filter_by(session_id=rid).count() == 0


def test_deleting_elderly_removes_everything(client, user, elderly, analyzer, app):
    app.config["FRAME_RETENTION_HOURS"] = 24
    upload(client, user, elderly)
    assert len(os.listdir(app.config["UPLOAD_DIR"])) == 1
    client.delete(f"/api/v1/elderly/{elderly['id']}", headers=user["h"])
    assert MonitoringSession.query.count() == 0 and GaitMetric.query.count() == 0
    assert os.listdir(app.config["UPLOAD_DIR"]) == []


def test_unfinished_sessions_are_recovered_after_restart(client, user, elderly, analyzer, app):
    app.config["FRAME_RETENTION_HOURS"] = 24
    analyzer.error = RuntimeError("boom")
    rec = upload(client, user, elderly).get_json()["data"]
    s = db.session.get(MonitoringSession, rec["id"])
    s.status = "processing"          # as if the server stopped mid-analysis
    db.session.commit()
    analyzer.error = None
    assert requeue_unfinished(app) == [rec["id"]]
    process(app, rec["id"])
    db.session.expire_all()
    assert db.session.get(MonitoringSession, rec["id"]).status == "done"


def test_upload_keeps_when_an_older_video_was_filmed(client, user, elderly, analyzer):
    from datetime import timedelta

    from app.models import utcnow
    url = f"/api/v1/elderly/{elderly['id']}/recordings"
    when = (utcnow() - timedelta(days=2)).replace(microsecond=0)
    r = client.post(url, data={**video_upload(), "captured_at": when.isoformat() + "Z"}, headers=user["h"])
    assert r.status_code == 202 and r.get_json()["data"]["captured_at"] == when.isoformat() + ".000Z"
    for bad in ("2026-10-25T01:22:30", (utcnow() + timedelta(hours=1)).isoformat() + "Z",
                (utcnow() - timedelta(days=4)).isoformat() + "Z", "yesterday"):
        r = client.post(url, data={**video_upload(), "captured_at": bad}, headers=user["h"])
        assert r.status_code == 422 and "captured_at" in r.get_json()["error"]["details"], bad
    assert analyzer.calls == 1


def test_list_reads_the_walks_in_a_few_queries(client, user, elderly, analyzer, app):
    # 28 Nov 2026 (docs/mobile-performance.md): the list loaded each walk's analysis and assessment one by one, 206
    # queries for 100 walks; on Azure each query is a round trip to MySQL (661 ms for the list).
    from sqlalchemy import event

    for _ in range(6):
        upload(client, user, elderly)
    queries = []
    with app.app_context():
        engine = db.engine
    listener = lambda *a, **k: queries.append(1)  # noqa: E731
    event.listen(engine, "before_cursor_execute", listener)
    try:
        body = client.get(f"/api/v1/elderly/{elderly['id']}/recordings?limit=100", headers=user["h"]).get_json()
    finally:
        event.remove(engine, "before_cursor_execute", listener)
    assert len(body["data"]) == 6 and all(r["quality_passed"] is not None for r in body["data"])
    assert all(r["assessment_outcome"] is not None for r in body["data"])
    assert len(queries) <= 8, len(queries)      # not one or two per walk
