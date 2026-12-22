"""docs/live-fall-protocol.md (plan B, server side): live frames from the camera, the shipped fall detector on the
last seconds, one alert at once, merged with the later recorded alert. A fake pose estimator stands in for MediaPipe."""
import base64
from datetime import timedelta

import numpy as np
import pytest

from app.alerts import check_session
from app.analysis import store_result
from app.extensions import db
from app.models import MonitoringSession, Notification, utcnow
from conftest import fake_result, load_engine

JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 2000 + b"\xff\xd9"
LIVE = "/api/v1/device/live-frame"


def pose(lying: bool) -> np.ndarray:
    """33 MediaPipe landmarks (x, y normalised, z, visibility): standing tall, or lying across the picture."""
    lm = np.zeros((33, 4))
    lm[:, 3] = 0.9
    for i in range(33):
        t = i / 32                                   # head (0) to feet (32)
        lm[i, 0], lm[i, 1] = (0.2 + 0.6 * t, 0.7) if lying else (0.5, 0.15 + 0.7 * t)
    lm[0, :2] = (0.18, 0.69) if lying else (0.5, 0.12)
    for j, k in ((23, 0.5), (24, 0.5), (25, 0.7), (26, 0.7), (27, 0.9), (28, 0.9), (11, 0.25), (12, 0.25)):
        lm[j, 0], lm[j, 1] = (0.2 + 0.6 * k, 0.7 + (0.01 if j % 2 else -0.01)) if lying else (0.5 + (0.02 if j % 2 else -0.02), 0.15 + 0.7 * k)
    return lm


class FakePose:
    def __init__(self):
        self.lying = False
        self.calls = 0

    def __call__(self, jpeg: bytes):
        self.calls += 1
        return pose(self.lying), 320, 240


@pytest.fixture()
def camera(client, user, elderly):
    r = client.post(f"/api/v1/elderly/{elderly['id']}/devices", json={"name": "Corridor"}, headers=user["h"])
    return {"id": r.get_json()["data"]["id"], "h": {"X-Device-Key": r.get_json()["data"]["device_key"]}}


@pytest.fixture()
def live(app):
    from app import live_fall
    live_fall.reset()
    fake = FakePose()
    app.config["LIVE_FALL"] = True
    app.config["LIVE_FALL_ASYNC"] = False             # these tests check the detector path itself, in the request
    app.extensions["live_pose"] = fake
    yield fake
    app.extensions.pop("live_pose", None)


def send(client, camera, t_ms):
    return client.post(LIVE, data=JPEG, headers={**camera["h"], "Content-Type": "image/jpeg",
                                                "X-Frame-Time-Ms": str(t_ms)})


def falls():
    return Notification.query.filter_by(alert_type="possible_fall").all()


def test_needs_a_camera_key_and_a_jpeg(client, camera, live):
    assert client.post(LIVE, data=JPEG, headers={"Content-Type": "image/jpeg"}).status_code == 401
    bad = client.post(LIVE, data=b"not a jpeg", headers={**camera["h"], "Content-Type": "image/jpeg"})
    assert bad.status_code == 422
    big = client.post(LIVE, data=b"\xff\xd8" + b"\x00" * 300_000 + b"\xff\xd9",
                      headers={**camera["h"], "Content-Type": "image/jpeg"})
    assert big.status_code in (413, 422)


def test_switched_off_accepts_and_checks_nothing(app, client, camera):
    app.config["LIVE_FALL"] = False
    r = send(client, camera, 0)
    assert r.status_code == 202 and r.get_json()["data"] == {"accepted": True, "checked": False}


def test_standing_never_alerts(client, camera, live):
    for i in range(12):
        assert send(client, camera, i * 500).get_json()["data"]["checked"] is True
    assert falls() == []


def test_lying_down_alerts_once_and_at_once(client, camera, live):
    for i in range(6):
        send(client, camera, i * 500)
    live.lying = True
    for i in range(6, 30):                            # 12 s lying: one alert, not one per frame
        send(client, camera, i * 500)
    (n,) = falls()
    assert n.details["live"] is True and n.details["device_id"] == camera["id"] and n.session_id is None
    assert "possible fall" in n.message.lower() and "corridor" in n.message.lower()
    assert "experimental" not in n.message.lower()                    # short text (owner, 6 Dec 2026)


def test_no_live_frame_is_written_to_disk(app, client, camera, live, tmp_path):
    import os
    before = sum(len(f) for _, _, f in os.walk(app.config["UPLOAD_DIR"]))
    for i in range(5):
        send(client, camera, i * 500)
    assert sum(len(f) for _, _, f in os.walk(app.config["UPLOAD_DIR"])) == before


def test_the_recorded_fall_joins_the_live_alert(app, client, user, elderly, camera, live):
    app.config["FALL_ALERT"] = True
    live.lying = True
    for i in range(12):
        send(client, camera, i * 500)
    assert len(falls()) == 1
    load_engine()
    from gait_engine.schemas import PossibleFall
    t = utcnow() - timedelta(seconds=20)
    s = MonitoringSession(elderly_id=elderly["id"], device_id=camera["id"], origin="device", status="done",
                          captured_at=t, finished_at=utcnow())
    db.session.add(s)
    db.session.flush()
    store_result(s, fake_result(passed=False, origin="device", fall=PossibleFall(15.0, "lying across the picture")), {})
    db.session.commit()
    check_session(s)
    (n,) = falls()
    assert n.session_id == s.id                         # the replay of the live alert's walk


# ---------------------------------------------------------------- LF-08, LF-09 (owner, 5 Dec 2026, option A)

def raise_live_alert(client, camera, live):
    live.lying = True
    for i in range(12):
        send(client, camera, i * 500)
    (n,) = falls()
    return n


def test_the_frame_that_raised_the_alert_is_kept_and_only_its_family_sees_it(client, user, camera, live):
    n = raise_live_alert(client, camera, live)
    assert n.details.get("snapshot")
    r = client.get(f"/api/v1/notifications/{n.id}/snapshot", headers=user["h"])
    assert r.status_code == 200 and r.mimetype == "image/jpeg" and r.data == JPEG
    from conftest import auth, register
    other = auth(register(client, email="c@example.com", name="Carol"))
    assert client.get(f"/api/v1/notifications/{n.id}/snapshot", headers=other).status_code == 404
    assert client.get(f"/api/v1/notifications/{n.id}/snapshot").status_code == 401


def test_frames_without_a_fall_leave_no_file(app, client, camera, live):
    import os
    for i in range(8):
        send(client, camera, i * 500)
    folder = os.path.join(app.config["UPLOAD_DIR"], "alert_snapshots")
    assert not os.path.isdir(folder) or os.listdir(folder) == []


def test_the_push_carries_no_picture(app, client, camera, live, tmp_path):
    """Option A: the snapshot never reaches the lock screen; the push is text only."""
    import json
    n = raise_live_alert(client, camera, live)
    from app.push_fcm import FcmSender
    key = tmp_path / "k.json"
    key.write_text(json.dumps({"project_id": "p"}), encoding="utf-8")
    msg = FcmSender(key, credentials=object(), session=object()).message(n, "token")
    text = json.dumps(msg)
    assert "image" not in text and "snapshot" not in text and "http" not in text.lower()


def test_an_old_snapshot_is_deleted_with_the_recordings(app, client, user, camera, live):
    import os
    import time
    n = raise_live_alert(client, camera, live)
    path = os.path.join(app.config["UPLOAD_DIR"], "alert_snapshots", f"{n.details['snapshot']}.jpg")
    assert os.path.isfile(path)
    app.config["FRAME_RETENTION_HOURS"] = 1
    old = time.time() - 2 * 3600
    os.utime(path, (old, old))
    from app.analysis import purge_alert_snapshots
    assert purge_alert_snapshots() == 1 and not os.path.exists(path)
    assert client.get(f"/api/v1/notifications/{n.id}/snapshot", headers=user["h"]).status_code == 404


def test_the_family_is_told_when_the_video_is_ready(app, client, user, elderly, camera, live):
    app.config["FALL_ALERT"] = True
    raise_live_alert(client, camera, live)
    load_engine()
    from gait_engine.schemas import PossibleFall
    s = MonitoringSession(elderly_id=elderly["id"], device_id=camera["id"], origin="device", status="done",
                          captured_at=utcnow() - timedelta(seconds=20), finished_at=utcnow())
    db.session.add(s)
    db.session.flush()
    store_result(s, fake_result(passed=False, origin="device", fall=PossibleFall(15.0, "lying across the picture")), {})
    db.session.commit()
    check_session(s)
    check_session(s)                                  # the sweep may look again: still one
    ready = Notification.query.filter_by(alert_type="fall_video_ready").all()
    assert len(ready) == 1 and ready[0].session_id == s.id
    assert "video" in ready[0].message.lower() and "GaitSafe AI" in ready[0].message
    assert len(falls()) == 1


def test_the_live_alert_gets_its_recording_even_when_the_recording_shows_no_fall(app, client, user, elderly, camera,
                                                                                  live):
    """Board test, 6 Dec 2026 (docs/live-fall-protocol.md): the live check raised the alert, but the recording's own
    analysis saw no fall (it ended early when the owner sat still), so the alert never got its video. LF-04 joins the
    live alert to the camera's recording of that moment whatever the recording's own result."""
    app.config["FALL_ALERT"] = True
    raise_live_alert(client, camera, live)
    load_engine()
    s = MonitoringSession(elderly_id=elderly["id"], device_id=camera["id"], origin="device", status="done",
                          captured_at=utcnow() - timedelta(seconds=20), finished_at=utcnow())
    db.session.add(s)
    db.session.flush()
    store_result(s, fake_result(passed=False, origin="device"), {})          # no fall in the recording
    db.session.commit()
    check_session(s)
    (n,) = falls()                                    # still one alert: the recording adds none of its own
    assert n.session_id == s.id
    ready = Notification.query.filter_by(alert_type="fall_video_ready").all()
    assert len(ready) == 1 and ready[0].session_id == s.id


def test_a_recording_without_a_fall_or_a_live_alert_raises_nothing(app, client, user, elderly, camera, live):
    app.config["FALL_ALERT"] = True
    load_engine()
    s = MonitoringSession(elderly_id=elderly["id"], device_id=camera["id"], origin="device", status="done",
                          captured_at=utcnow() - timedelta(seconds=20), finished_at=utcnow())
    db.session.add(s)
    db.session.flush()
    store_result(s, fake_result(passed=False, origin="device"), {})
    db.session.commit()
    check_session(s)
    assert falls() == [] and Notification.query.filter_by(alert_type="fall_video_ready").all() == []


class SlowPose(FakePose):
    """Stands in for the pose model on the 1-vCPU B1 plan: each frame takes a while."""
    def __init__(self, delay_s):
        super().__init__()
        self.delay_s = delay_s

    def __call__(self, jpeg: bytes):
        import time
        time.sleep(self.delay_s)
        return super().__call__(jpeg)


def test_the_camera_gets_its_answer_without_waiting_for_the_check(app, client, camera, live):
    """6 Dec 2026: with the check inside the request, the upload slowed (121 vs 206 KB/s) and one live answer took 14 s."""
    import time
    from app import live_fall
    slow = SlowPose(0.5)
    app.extensions["live_pose"] = slow
    app.config["LIVE_FALL_ASYNC"] = True
    start = time.perf_counter()
    r = send(client, camera, 0)
    assert r.status_code == 202 and time.perf_counter() - start < 0.2
    assert live_fall.drain(5)
    assert slow.calls == 1


def test_a_busy_check_keeps_only_the_newest_frame_and_still_alerts(app, client, camera, live, monkeypatch):
    import threading
    from app import alerts, live_fall
    # sqlite:// is one connection for both threads: a request's commit in the middle of the alert's savepoint ends it
    # ("no such savepoint"). In MySQL each thread has its own connection. So here they take turns with the database.
    turn, alert = threading.Lock(), alerts.live_fall_alert

    def alert_alone(*a, **k):
        with turn:
            return alert(*a, **k)
    monkeypatch.setattr(alerts, "live_fall_alert", alert_alone)
    load_engine()                                      # loaded before: only the very first frame pays for it
    import gait_engine.stability  # noqa: F401
    import gait_engine.config  # noqa: F401
    slow = SlowPose(0.3)
    app.extensions["live_pose"] = slow
    app.config["LIVE_FALL_ASYNC"] = True
    import time
    for i in range(40):                                # camera clock: 4 frames a second, 3 s standing, 7 s lying
        slow.lying = i >= 12
        with turn:
            send(client, camera, i * 250)
        time.sleep(0.1)                                # they arrive faster than the 0.3 s check runs
    assert live_fall.drain(10)
    assert slow.calls < 40                             # frames that waited behind a newer one were skipped
    assert len(falls()) == 1                           # still enough frames for the detector


# ---- 6 Dec 2026, owner: the live check runs in the Azure Function, not in the web app (LIVE_FALL_MODE=queue).
# The web app only puts each frame on a Storage queue; the Function takes it and runs the same check.

class FakeQueue:
    def __init__(self):
        self.sent = []

    def send_message(self, body):
        self.sent.append(body)


@pytest.fixture()
def queued(app, live):
    q = FakeQueue()
    app.config["LIVE_FALL_MODE"] = "queue"
    app.extensions["live_queue"] = q
    yield q


def test_the_web_app_only_queues_the_frame(app, client, camera, live, queued):
    r = send(client, camera, 1500)
    assert r.status_code == 202 and r.get_json()["data"] == {"accepted": True, "checked": True, "fall": False, "fall_alert": None}
    assert live.calls == 0                                    # no pose model in the web app
    (body,) = queued.sent
    from app import live_fall
    device_id, t_s, jpeg, seen_at = live_fall.unpack(base64.b64decode(body))
    assert device_id == camera["id"] and t_s == 1.5 and jpeg == JPEG and seen_at is not None   # arrival time, UTC


def test_the_queue_message_is_text_the_functions_host_can_read(app, client, camera, live, queued):
    """Azure, 6 Dec 2026 22:46: every live_fall_check failed with DecoderFallbackException because the host turns
    the (base64-decoded) message into text before Python sees it, and a JPEG is not text. The message is therefore
    base64 text inside the queue's own base64."""
    frame = bytes([255, 216]) + bytes(range(256)) * 117 + bytes([255, 217])     # 30 KB, every byte value
    r = client.post(LIVE, data=frame, headers={**camera["h"], "Content-Type": "image/jpeg", "X-Frame-Time-Ms": "0"})
    assert r.get_json()["data"]["checked"] is True
    (body,) = queued.sent
    assert isinstance(body, str) and body.isascii()        # what the host decodes and hands over as text
    from app import live_fall
    assert live_fall.unpack(base64.b64decode(body))[2] == frame
    assert len(base64.b64encode(body.encode())) <= 64 * 1024       # the queue's own base64 still fits 64 KB


def test_a_frame_too_big_for_a_queue_message_is_skipped_not_refused(app, client, camera, live, queued):
    big = b"\xff\xd8" + b"\x00" * 60_000 + b"\xff\xd9"
    r = client.post(LIVE, data=big, headers={**camera["h"], "Content-Type": "image/jpeg", "X-Frame-Time-Ms": "0"})
    assert r.status_code == 202 and r.get_json()["data"]["checked"] is False
    assert queued.sent == []


def test_the_function_finds_the_fall_from_the_queued_frames(app, client, camera, live, queued):
    from app import live_fall
    for i in range(6):
        send(client, camera, i * 500)
    live.lying = True
    for i in range(6, 30):
        send(client, camera, i * 500)
    assert falls() == []                                      # nothing checked in the web app
    for body in queued.sent:                                  # what the Function gets: the text, as bytes
        live_fall.handle_message(app, body.encode())
    (n,) = falls()
    assert n.details["live"] is True and n.details["device_id"] == camera["id"]


def test_the_function_skips_a_frame_older_than_one_it_already_checked(app, client, camera, live, queued):
    from app import live_fall
    for t in (0, 500, 1000):
        send(client, camera, t)
    send(client, camera, 700)                                 # arrived late (two at once in the Function)
    for body in queued.sent:
        live_fall.handle_message(app, body.encode())
    assert live.calls == 3


def test_the_function_drops_a_frame_of_an_unknown_camera(app, live):
    from app import live_fall
    live_fall.handle_message(app, live_fall.wire(live_fall.pack("no-such-camera", 1.0, JPEG)).encode())
    assert live.calls == 0 and falls() == []


# ---- One fall, one alert (owner, 6 Dec 2026: the staged fall gave a live alert at 02:35 and a second possible_fall
# at 02:37 from the next recording while the owner still lay on the floor; "我觉得应该合并").

def recording_with_fall(elderly, camera, captured_at, fall=True, fall_at=5.0, burst=False):
    """burst: with the camera's frame folder, as on the board (its duration, 10 s, comes from the analysis)."""
    load_engine()
    from gait_engine.schemas import PossibleFall
    from app.models import GaitVideo
    s = MonitoringSession(elderly_id=elderly["id"], device_id=camera["id"], origin="device", status="done",
                          captured_at=captured_at, finished_at=captured_at + timedelta(seconds=30))
    if burst:
        s.video = GaitVideo(stored_path=None, original_filename="Corridor burst", video_format="jpeg_burst")
    db.session.add(s)
    db.session.flush()
    store_result(s, fake_result(passed=False, origin="device",
                                fall=PossibleFall(fall_at, "lying across the picture") if fall else None), {})
    db.session.commit()
    check_session(s)
    return s


def test_the_next_recording_of_the_same_fall_joins_the_live_alert(app, client, user, elderly, camera, live):
    app.config["FALL_ALERT"] = True
    n = raise_live_alert(client, camera, live)
    first = recording_with_fall(elderly, camera, utcnow() - timedelta(seconds=20))
    second = recording_with_fall(elderly, camera, utcnow() + timedelta(seconds=130),   # outside LIVE_MATCH_S
                                 fall_at=0.5)                            # still on the floor when it starts
    (only,) = falls()
    assert only.id == n.id and only.session_id == first.id
    assert second.id in only.details.get("later_recordings", [])


# Board test, 13 Dec 2026 18:32-18:34: recordings came one after another, and each live alert was joined to the first
# recording analysed within its time window: the 18:32 fall got an earlier 8 s recording with no fall in it, and the
# 18:34 fall got the 18:32 fall's video. A live alert now keeps when its fall was seen (frame_at), and only the
# recording that was filming then takes it. A device recording's captured_at is when its upload began, right after
# filming (the board records first), so it was filmed from captured_at - duration to captured_at.
def test_a_live_alert_goes_to_the_recording_that_was_filming_its_fall(app, client, user, elderly, camera, live):
    app.config["FALL_ALERT"] = True
    n = raise_live_alert(client, camera, live)
    assert n.details.get("frame_at")
    before = recording_with_fall(elderly, camera, utcnow() - timedelta(seconds=30), fall=False, burst=True)  # ended 30 s ago
    during = recording_with_fall(elderly, camera, utcnow() + timedelta(seconds=3), burst=True)   # filmed 7 s ago to now + 3 s
    (only,) = falls()
    assert only.id == n.id and only.session_id == during.id
    ready = Notification.query.filter_by(alert_type="fall_video_ready").all()
    assert [r.session_id for r in ready] == [during.id]
    assert before.id != during.id


def test_two_recordings_of_one_fall_give_one_alert(app, user, elderly, camera):
    app.config["FALL_ALERT"] = True
    t = utcnow() - timedelta(minutes=3)
    first = recording_with_fall(elderly, camera, t)
    recording_with_fall(elderly, camera, t + timedelta(seconds=90), fall_at=0.5)
    (only,) = falls()
    assert only.session_id == first.id


# Owner, 6 Dec 2026 23:30: "每次跌倒各一条" - only the same fall is merged. A recording whose person is upright first
# and then falls is a new fall, even within FALL_MERGE_S.
def test_a_new_fall_after_getting_up_is_a_new_alert(app, user, elderly, camera):
    app.config["FALL_ALERT"] = True
    t = utcnow() - timedelta(minutes=3)
    recording_with_fall(elderly, camera, t)
    recording_with_fall(elderly, camera, t + timedelta(seconds=90), fall_at=5.0)
    assert len(falls()) == 2


def test_a_live_fall_after_standing_up_is_a_new_alert(app, client, camera, live):
    live.lying = True
    for i in range(12):                               # 6 s lying: the first alert
        send(client, camera, i * 500)
    live.lying = False
    for i in range(12, 24):                           # 6 s standing again
        send(client, camera, i * 500)
    live.lying = True
    for i in range(24, 36):                           # the second fall, within LIVE_ALERT_GAP_S of the first
        send(client, camera, i * 500)
    assert len(falls()) == 2


def test_lying_on_without_getting_up_stays_one_live_alert(app, client, camera, live):
    app.config["LIVE_ALERT_GAP_S"] = 10
    live.lying = True
    for i in range(80):                               # 40 s on the floor, longer than the gap
        send(client, camera, i * 500)
    assert len(falls()) == 1


def test_a_fall_more_than_five_minutes_later_is_a_new_alert(app, user, elderly, camera):
    app.config["FALL_ALERT"] = True
    t = utcnow() - timedelta(minutes=20)
    recording_with_fall(elderly, camera, t)
    recording_with_fall(elderly, camera, t + timedelta(minutes=6))
    assert len(falls()) == 2


def test_a_live_alert_right_after_a_recorded_one_is_not_sent_again(app, client, user, elderly, camera, live):
    app.config["FALL_ALERT"] = True
    recording_with_fall(elderly, camera, utcnow() - timedelta(seconds=60))
    live.lying = True
    for i in range(12):
        send(client, camera, i * 500)
    assert len(falls()) == 1


# Board test, 13 Dec 2026 17:21-17:28: every recording ran on a new Function instance, so the memory of the person
# getting up was empty, and four new falls within FALL_MERGE_S of the last alert were dropped as the same fall (no live
# alert, no picture). Seen upright in this window before the fall is enough: a new fall, a new live alert.
def test_walking_in_then_falling_soon_after_an_earlier_fall_is_a_new_live_alert(app, client, user, elderly, camera,
                                                                                live):
    app.config["FALL_ALERT"] = True
    recording_with_fall(elderly, camera, utcnow() - timedelta(minutes=3))   # the earlier fall, already alerted
    live.lying = False
    for i in range(12):                               # a new instance, nothing in memory: 6 s walking in upright
        send(client, camera, i * 500)
    live.lying = True
    for i in range(12, 24):                           # then the fall
        send(client, camera, i * 500)
    assert len(falls()) == 2


# Board test, 7 Dec 2026 00:06 (owner fell, got up during the upload, fell again): the first recording took both live
# alerts, and the fall clip of the second fall then raised a third alert of its own. One fall, one alert, one video.

def video_ready():
    return Notification.query.filter_by(alert_type="fall_video_ready").all()


def test_each_recording_takes_one_live_alert_and_the_fall_clip_takes_the_next(app, user, elderly, camera):
    app.config["FALL_ALERT"] = True
    first_fall = live_alert_row(elderly, camera, 40)
    second_fall = live_alert_row(elderly, camera, 37)
    first = recording_with_fall(elderly, camera, utcnow() - timedelta(seconds=52))
    assert db.session.get(Notification, first_fall.id).session_id == first.id
    assert db.session.get(Notification, second_fall.id).session_id is None
    clip = recording_with_fall(elderly, camera, utcnow() - timedelta(seconds=12), fall_at=8.0)  # 25 s after the alert
    assert db.session.get(Notification, second_fall.id).session_id == clip.id
    assert len(falls()) == 2 and len(video_ready()) == 2


def test_a_recording_takes_back_its_own_live_alert_on_a_re_check(app, user, elderly, camera):
    app.config["FALL_ALERT"] = True
    n = live_alert_row(elderly, camera, 40)
    s = recording_with_fall(elderly, camera, utcnow() - timedelta(seconds=52))
    check_session(s)
    assert db.session.get(Notification, n.id).session_id == s.id and len(falls()) == 1 and len(video_ready()) == 1


# ---- LF-10: the answer tells the board a fall was seen (the check runs later, in the Function) ----

def other_camera(client, user, elderly):
    r = client.post(f"/api/v1/elderly/{elderly['id']}/devices", json={"name": "Bedroom"}, headers=user["h"])
    return {"id": r.get_json()["data"]["id"], "h": {"X-Device-Key": r.get_json()["data"]["device_key"]}}


def live_alert_row(elderly, camera, age_s):
    from app.models import FamilyMember
    n = Notification(family_member_id=FamilyMember.query.first().id, elderly_id=elderly["id"],
                     alert_type="possible_fall", message="m", details={"live": True, "device_id": camera["id"]}, dedup_key=f"t-{age_s}",
                     created_at=utcnow() - timedelta(seconds=age_s))
    db.session.add(n)
    db.session.commit()
    return n


def test_the_answer_says_fall_after_a_live_alert_of_this_camera(app, client, user, elderly, camera, live, queued):
    assert send(client, camera, 0).get_json()["data"]["fall"] is False
    n = live_alert_row(elderly, camera, 10)
    answer = send(client, camera, 1000).get_json()["data"]
    assert answer["fall"] is True and answer["fall_alert"] == n.id
    assert send(client, other_camera(client, user, elderly), 1000).get_json()["data"]["fall"] is False


def test_an_alert_older_than_a_minute_no_longer_says_fall(app, client, elderly, camera, live, queued):
    live_alert_row(elderly, camera, 61)
    assert send(client, camera, 0).get_json()["data"]["fall"] is False


def test_the_answer_says_fall_in_the_web_check_too(client, camera, live):
    live.lying = True
    answers = [send(client, camera, i * 500).get_json()["data"]["fall"] for i in range(12)]
    assert answers[0] is False and answers[-1] is True


def test_switched_off_has_no_fall_key(app, client, camera):
    app.config["LIVE_FALL"] = False
    assert "fall" not in send(client, camera, 0).get_json()["data"]


def test_a_live_alert_made_before_u73_follows_the_language_switch(client, user, camera, live):
    """docs/app-issues.md U73 (owner, 14 Dec 2026: "部署前的也要"): an old live alert, without its stored text key,
    is rebuilt from its camera and the time it was made."""
    from app.alert_texts import TEXT_KEY
    from app.alerts import _local_time
    settings = "/api/v1/me/settings"
    client.put(settings, json={"language": "zh"}, headers=user["h"])
    n = raise_live_alert(client, camera, live)
    assert "Corridor" in n.message and "看到" in n.message
    n.details = {k: v for k, v in n.details.items() if k != TEXT_KEY}
    db.session.commit()
    client.put(settings, json={"language": "en"}, headers=user["h"])
    msg = client.get("/api/v1/notifications", headers=user["h"]).get_json()["data"][0]["message"]
    assert "Corridor" in msg and _local_time(n.created_at).strftime("%d %b %H:%M") in msg
    assert not any("一" <= ch <= "鿿" for ch in msg)


# ---- LF-14: the person is tracked from frame to frame (owner, 20 Dec 2026)

class FakeMarker:
    """Stands in for one MediaPipe landmarker."""
    def __init__(self, video):
        self.video, self.seen, self.closed = video, [], False

    def detect(self, image):
        self.seen.append(None)
        return type("R", (), {"pose_landmarks": []})()

    def detect_for_video(self, image, ms):
        self.seen.append(ms)
        return type("R", (), {"pose_landmarks": []})()

    def close(self):
        self.closed = True


@pytest.fixture()
def markers(monkeypatch):
    from app.live_fall import LivePose
    made = []

    def new(self, video):
        made.append(FakeMarker(video))
        return made[-1]
    monkeypatch.setattr(LivePose, "_new", new)
    return made


def real_jpeg() -> bytes:
    import cv2
    return cv2.imencode(".jpg", np.zeros((24, 32, 3), np.uint8))[1].tobytes()


def test_one_tracker_per_camera(markers):
    from app.live_fall import LivePose
    est, jpg = LivePose(), real_jpeg()
    for ms in (1000, 1333, 1666):
        assert est.track("a", ms, jpg) == ([], 32, 24)
    est.track("b", 500, jpg)
    est.track("a", 2000, jpg)
    assert [m.seen for m in markers] == [[1000, 1333, 1666, 2000], [500]] and all(m.video for m in markers)
    assert est.track("a", 2333, b"not a jpeg") is None


def test_tracking_starts_again_after_a_gap_or_a_camera_restart(markers):
    from app.live_fall import TRACK_GAP_S, LivePose
    est, jpg = LivePose(), real_jpeg()
    est.track("a", 10_000, jpg)
    est.track("a", 10_000 + int(TRACK_GAP_S * 1000), jpg)          # a few lost frames: still the same person
    est.track("a", 60_000, jpg)                                    # the next recording
    est.track("a", 2_000, jpg)                                     # the camera restarted its clock
    assert [len(m.seen) for m in markers] == [2, 1, 1]
    assert [m.closed for m in markers] == [True, True, False]


def test_a_quiet_cameras_tracker_is_closed(markers, monkeypatch):
    from app import live_fall
    est, jpg, now = live_fall.LivePose(), real_jpeg(), [0.0]
    monkeypatch.setattr(live_fall.time, "monotonic", lambda: now[0])
    est.track("a", 1000, jpg)
    now[0] = live_fall.TRACK_IDLE_S + 1
    est.track("b", 1000, jpg)
    assert [m.closed for m in markers] == [True, False]
    est.track("a", 1333, jpg)                                      # back again: a new tracker
    assert len(markers) == 3


def test_the_live_check_tracks_unless_switched_off(app, client, camera, live, markers):
    from app.live_fall import LivePose
    app.extensions["live_pose"] = LivePose()
    jpg = real_jpeg()
    head = {**camera["h"], "Content-Type": "image/jpeg"}
    for ms in (1000, 1333):
        client.post(LIVE, data=jpg, headers={**head, "X-Frame-Time-Ms": str(ms)})
    app.config["LIVE_TRACK"] = False
    client.post(LIVE, data=jpg, headers={**head, "X-Frame-Time-Ms": "1666"})
    app.config["LIVE_TRACK"] = True
    assert [(m.video, m.seen) for m in markers] == [(True, [1000, 1333]), (False, [None])]
