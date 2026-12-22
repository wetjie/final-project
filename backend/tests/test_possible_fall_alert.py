"""Owner's decision, 30 Nov 2026: the experimental fall detector is shipped as an alert, with its measured accuracy
stated (docs/stability-protocol.md: 18 of 25 staged falls found, 3 of 25 other activities alerted). One alert per
recording, also when the walk failed the gait checks; never for a late upload; never claims a diagnosis."""
from datetime import timedelta

import pytest

from app.alerts import check_session
from app.analysis import store_result
from app.extensions import db
from app.models import MonitoringSession, Notification, utcnow
from conftest import fake_result, load_engine


@pytest.fixture(autouse=True)
def fall_alert_on(app):
    app.config["FALL_ALERT"] = True


def fall():
    load_engine()
    from gait_engine.schemas import PossibleFall
    return PossibleFall(4.2, "lying across the picture (body wider than tall)")


def recording(elderly_id, result, uploaded_late=False):
    t = utcnow() - (timedelta(days=3) if uploaded_late else timedelta(minutes=2))
    s = MonitoringSession(elderly_id=elderly_id, origin="local_video", status="done", captured_at=t, finished_at=t)
    db.session.add(s)
    db.session.flush()
    store_result(s, result, {})
    db.session.commit()
    return s


def falls():
    return Notification.query.filter_by(alert_type="possible_fall").all()


def test_a_fall_in_a_failed_walk_alerts_once_with_its_accuracy(client, user, elderly):
    s = recording(elderly["id"], fake_result(passed=False, origin="local_video", fall=fall()))
    assert s.analysis.to_dict()["fall"] == {"time_s": 4.2, "reason": "lying across the picture (body wider than tall)"}
    check_session(s)
    check_session(s)                                   # the sweep may look again: still one
    (n,) = falls()
    assert n.session_id == s.id and n.details["fall"]["time_s"] == 4.2
    assert "Possible fall" in n.message and "experimental" not in n.message.lower()   # owner, 6 Dec 2026
    # the shipped detector is §6 since 6 Dec 2026: GMDCSA24 0.924 / 0.605 (docs/stability-protocol.md)
    assert "on the floor" in n.message                       # short text, no test figures (owner, 6 Dec 2026)
    assert "experimental" not in n.message.lower() and "Check on" in n.message      # owner, 6 Dec 2026


def test_no_fall_no_alert(client, user, elderly):
    check_session(recording(elderly["id"], fake_result(origin="local_video")))
    assert falls() == []


def test_switched_off_no_alert(app, client, user, elderly):
    app.config["FALL_ALERT"] = False
    check_session(recording(elderly["id"], fake_result(origin="local_video", fall=fall())))
    assert falls() == []


def test_a_late_upload_sends_no_fall_alert(client, user, elderly):
    check_session(recording(elderly["id"], fake_result(origin="local_video", fall=fall()), uploaded_late=True))
    assert falls() == []


# ---- The recording's alert has a picture too (owner, 20 Dec 2026: "为什么没有snapshot", "录像分析也应该有"): the 02:59
# fall was found by the recording only, and only the live check kept its frame (docs/app-issues.md U90).

def picture(k: int) -> bytes:
    return b"\xff\xd8 frame " + str(k).encode()


def camera_recording(app, elderly_id, fall=True, first_ms=0, frames=30):
    """A camera burst, 5 frames a second, in two chunks; the fall of fall() starts at 4.2 s."""
    import os
    from app.burst_format import pack
    from app.models import GaitVideo
    t = utcnow() - timedelta(minutes=2)
    s = MonitoringSession(elderly_id=elderly_id, origin="device", status="done", captured_at=t, finished_at=t)
    db.session.add(s)
    db.session.flush()
    folder = os.path.join(app.config["UPLOAD_DIR"], f"{s.id}_burst")
    os.makedirs(folder)
    shots = [(first_ms + k * 200, picture(k)) for k in range(frames)]
    for i, part in enumerate((shots[:15], shots[15:])):
        with open(os.path.join(folder, f"chunk_{i:05d}.pgb"), "wb") as f:
            f.write(pack(part))
    s.video = GaitVideo(stored_path=folder, original_filename="Corridor burst", video_format="jpeg_burst")
    store_result(s, fake_result(passed=False, origin="device", fall=globals()["fall"]() if fall else None), {})
    db.session.commit()
    return s


def snapshots(app):
    import os
    folder = os.path.join(app.config["UPLOAD_DIR"], "alert_snapshots")
    return sorted(os.listdir(folder)) if os.path.isdir(folder) else []


@pytest.mark.parametrize("first_ms", [0, 700])
def test_the_recordings_alert_shows_the_person_on_the_floor(app, client, user, elderly, first_ms):
    s = camera_recording(app, elderly["id"], first_ms=first_ms)
    check_session(s)
    check_session(s)                                   # a re-check keeps the same one picture
    (n,) = falls()
    r = client.get(f"/api/v1/notifications/{n.id}/snapshot", headers=user["h"])
    # inside the first second on the floor (4.2 to 5.2 s), not its first moment, when the person may still be falling
    assert r.status_code == 200 and r.data in [picture(k) for k in (23, 24)]
    assert len(snapshots(app)) == 1
    from conftest import auth, register
    other = auth(register(client, email="c@example.com", name="Carol"))
    assert client.get(f"/api/v1/notifications/{n.id}/snapshot", headers=other).status_code == 404


def test_a_recording_without_a_fall_keeps_no_picture(app, client, user, elderly):
    check_session(camera_recording(app, elderly["id"], fall=False))
    assert falls() == [] and snapshots(app) == []


def test_the_alert_is_still_sent_when_its_frames_cannot_be_read(app, client, user, elderly):
    import os
    import shutil
    gone = camera_recording(app, elderly["id"])
    shutil.rmtree(gone.video.stored_path)
    check_session(gone)
    (n,) = falls()
    assert not n.details.get("snapshot")
    broken = camera_recording(app, elderly["id"])
    with open(os.path.join(broken.video.stored_path, "chunk_00000.pgb"), "wb") as f:
        f.write(b"not a chunk")
    check_session(broken)
    assert [n.details.get("snapshot") for n in falls() if n.session_id == broken.id] == [None]
