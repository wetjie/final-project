"""docs/app-issues.md U97 (owner, 21 Dec 2026: Camera off is switched off in Settings but still in Notifications)."""
from app.extensions import db
from app.models import ElderlyUser, Notification


def note(elderly_id, kind, n):
    member = db.session.get(ElderlyUser, elderly_id).family_members[0]
    db.session.add(Notification(family_member_id=member.id, elderly_id=elderly_id, alert_type=kind, message=f"m {kind}",
                                details={}, dedup_key=f"{kind}:{n}", is_simulated=False))
    db.session.commit()


def inbox(client, user, **q):
    body = client.get("/api/v1/notifications", headers=user["h"], query_string=q).get_json()
    return [n["alert_type"] for n in body["data"]], body["meta"]


def switch(client, user, **fields):
    r = client.put("/api/v1/me/settings", json=fields, headers=user["h"])
    assert r.status_code == 200, r.get_json()


def test_camera_notices_leave_the_inbox_while_the_switch_is_off_and_come_back(client, user, elderly):
    for i, k in enumerate(("device_offline", "device_online", "day_result", "possible_fall")):
        note(elderly["id"], k, i)
    assert inbox(client, user)[1]["total"] == 4
    switch(client, user, alert_camera=False)
    kinds, meta = inbox(client, user)
    assert sorted(kinds) == ["day_result", "possible_fall"]
    assert meta["total"] == 2 and meta["unread"] == 2             # the red dot follows what is shown
    switch(client, user, alert_camera=True)
    assert inbox(client, user)[1]["total"] == 4                   # nothing was deleted


def test_health_alerts_stay_in_the_inbox_when_their_push_is_off(client, user, elderly):
    for i, k in enumerate(("sway_change", "gait_change", "possible_fall")):
        note(elderly["id"], k, i)
    switch(client, user, alert_sway=False, alert_walking=False, alert_camera=False, notification_enabled=False)
    assert sorted(inbox(client, user)[0]) == ["gait_change", "possible_fall", "sway_change"]


def test_pages_do_not_skip_when_camera_notices_are_hidden(client, user, elderly):
    for i in range(3):
        note(elderly["id"], "device_offline", i)
        note(elderly["id"], "day_result", i)
    switch(client, user, alert_camera=False)
    assert [len(inbox(client, user, limit=2, offset=o)[0]) for o in (0, 2)] == [2, 1]
