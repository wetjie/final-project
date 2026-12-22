"""ANALYSIS_MODE=queue (docs/azure-functions.md): the web app puts each walk on an Azure Storage queue and the
Azure Function analyses it; the Function's timer does the sweep and housekeeping. The queue is a test fake here."""
from __future__ import annotations

import os
from datetime import timedelta

import pytest

from app import create_app
from app.analysis import REQUEUE_AFTER_MIN, periodic, process, requeue_waiting, submit
from app.config import ConfigError
from app.extensions import db
from app.models import GaitVideo, MonitoringSession, utcnow


class FakeQueue:
    def __init__(self, fail=False):
        self.sent, self.fail = [], fail

    def send_message(self, text):
        if self.fail:
            raise ConnectionError("queue unreachable")
        self.sent.append(text)


@pytest.fixture()
def queue_mode(app):
    app.config["ANALYSIS_MODE"] = "queue"
    q = FakeQueue()
    app.extensions["analysis_queue"] = q
    yield q
    app.config["ANALYSIS_MODE"] = "sync"


def session(eid, tmp_path, minutes_ago=0, status="queued"):
    folder = tmp_path / f"burst{minutes_ago}{status}"
    folder.mkdir()
    t = utcnow() - timedelta(minutes=minutes_ago)
    s = MonitoringSession(elderly_id=eid, origin="simulated", status=status, captured_at=t, created_at=t)
    s.video = GaitVideo(stored_path=str(folder), original_filename="walk", video_format="jpeg_burst")
    db.session.add(s)
    db.session.commit()
    return s


def test_queue_mode_needs_a_connection(monkeypatch, tmp_path):
    monkeypatch.delenv("ANALYSIS_QUEUE_CONNECTION", raising=False)
    with pytest.raises(ConfigError):
        create_app({"APP_ENV": "test", "SQLALCHEMY_DATABASE_URI": "sqlite://", "UPLOAD_DIR": str(tmp_path),
                    "ANALYSIS_MODE": "queue"})
    a = create_app({"APP_ENV": "test", "SQLALCHEMY_DATABASE_URI": "sqlite://", "UPLOAD_DIR": str(tmp_path),
                    "ANALYSIS_MODE": "queue", "ANALYSIS_QUEUE_CONNECTION": "UseDevelopmentStorage=true"})
    assert a.config["ANALYSIS_QUEUE_NAME"] == "walk-analysis"


def test_submit_sends_the_session_to_the_queue_and_does_not_analyse(app, elderly, analyzer, queue_mode, tmp_path):
    s = session(elderly["id"], tmp_path)
    submit(app, s.id)
    assert queue_mode.sent == [s.id] and analyzer.calls == 0
    assert db.session.get(MonitoringSession, s.id).status == "queued"


def test_a_failed_send_leaves_the_walk_queued_for_the_timer(app, elderly, analyzer, queue_mode, tmp_path):
    app.extensions["analysis_queue"] = FakeQueue(fail=True)
    s = session(elderly["id"], tmp_path)
    submit(app, s.id)                                           # does not raise
    assert db.session.get(MonitoringSession, s.id).status == "queued"


def test_the_function_analyses_once_and_ignores_a_repeated_message(app, elderly, analyzer, queue_mode, tmp_path):
    s = session(elderly["id"], tmp_path)
    process(app, s.id)
    process(app, s.id)                                          # the same message again (requeue or retry)
    db.session.expire_all()                                     # process() used its own app context
    assert analyzer.calls == 1 and db.session.get(MonitoringSession, s.id).status == "done"


def test_requeue_sends_only_walks_waiting_too_long(app, elderly, queue_mode, tmp_path):
    old = session(elderly["id"], tmp_path, minutes_ago=REQUEUE_AFTER_MIN + 1)
    session(elderly["id"], tmp_path, minutes_ago=1)                              # just queued: its message is fresh
    session(elderly["id"], tmp_path, minutes_ago=REQUEUE_AFTER_MIN + 2, status="done")
    assert requeue_waiting(app) == [old.id] and queue_mode.sent == [old.id]


def test_timer_runs_sweep_and_housekeeping_even_if_one_part_fails(app, elderly, queue_mode, tmp_path, monkeypatch):
    import app.alerts as alerts
    old = session(elderly["id"], tmp_path, minutes_ago=REQUEUE_AFTER_MIN + 1)
    monkeypatch.setattr(alerts, "sweep", lambda started_at=None: (_ for _ in ()).throw(RuntimeError("db hiccup")))
    out = periodic(app)
    assert out["sweep"] == "failed" and out["requeued"] == 1 and queue_mode.sent == [old.id]
    assert "expired_uploads" in out and "purged_videos" in out


def test_instance_dir_moves_the_instance_folder(monkeypatch, tmp_path):
    """The Function's code folder is read-only: INSTANCE_DIR points the instance folder somewhere writable."""
    monkeypatch.setenv("INSTANCE_DIR", str(tmp_path / "inst"))
    a = create_app({"APP_ENV": "test", "SQLALCHEMY_DATABASE_URI": "sqlite://", "UPLOAD_DIR": str(tmp_path / "up")})
    assert a.instance_path == str(tmp_path / "inst") and os.path.isdir(a.instance_path)
