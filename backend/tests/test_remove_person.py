"""docs/app-issues.md U47 (owner's decision, 29 Nov 2026): while other family members are linked to a person,
removing that person only unlinks the member who asked; the others keep everything. The last linked member's
removal deletes the person and all their recordings, analyses and cameras."""
from conftest import auth, register
from app.extensions import db
from app.models import ElderlyUser, Notification


def _shared(client, user, elderly):
    b = auth(register(client, email="b@example.com", name="Bob"))
    r = client.post(f"/api/v1/elderly/{elderly['id']}/members", json={"email": "b@example.com"}, headers=user["h"])
    assert r.status_code == 201
    return b


def test_removing_a_shared_person_only_unlinks_you(client, app, user, elderly):
    b = _shared(client, user, elderly)
    with app.app_context():
        e = db.session.get(ElderlyUser, elderly["id"])
        for m in e.family_members:
            db.session.add(Notification(family_member_id=m.id, elderly_id=e.id, alert_type="camera_offline", message="x",
                                     dedup_key=f"test-{m.id}"))
        db.session.commit()
    r = client.delete(f"/api/v1/elderly/{elderly['id']}", headers=user["h"])
    assert r.status_code == 200
    assert r.get_json()["data"] == {"unlinked": elderly["id"], "scope": "your_link"}
    # you no longer see the person, nor your alerts about them
    assert client.get(f"/api/v1/elderly/{elderly['id']}", headers=user["h"]).status_code == 404
    assert client.get("/api/v1/elderly", headers=user["h"]).get_json()["data"] == []
    # the other member keeps the person and their own alerts
    detail = client.get(f"/api/v1/elderly/{elderly['id']}", headers=b)
    assert detail.status_code == 200
    assert [m["full_name"] for m in detail.get_json()["data"]["family_members"]] == ["Bob"]
    with app.app_context():
        assert Notification.query.filter_by(elderly_id=elderly["id"]).count() == 1


def test_the_last_member_removing_deletes_everything(client, app, user, elderly):
    b = _shared(client, user, elderly)
    assert client.delete(f"/api/v1/elderly/{elderly['id']}", headers=user["h"]).status_code == 200
    r = client.delete(f"/api/v1/elderly/{elderly['id']}", headers=b)
    assert r.status_code == 200
    assert r.get_json()["data"] == {"deleted": elderly["id"], "scope": "everything"}
    with app.app_context():
        assert db.session.get(ElderlyUser, elderly["id"]) is None


def test_a_stranger_cannot_remove_the_person(client, user, elderly):
    c = auth(register(client, email="c@example.com", name="Carol"))
    assert client.delete(f"/api/v1/elderly/{elderly['id']}", headers=c).status_code == 404
    assert client.get(f"/api/v1/elderly/{elderly['id']}", headers=user["h"]).status_code == 200
