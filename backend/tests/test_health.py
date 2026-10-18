import re

ISO_UTC = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z$")


def test_health_reports_real_database_status(client):
    res = client.get("/api/v1/health")
    assert res.status_code == 200
    body = res.get_json()
    assert set(body) == {"data", "error", "meta"}
    assert body["error"] is None
    assert body["data"]["status"] == "ok"
    assert body["data"]["database"] == "ok"
    assert body["data"]["environment"] == "test"


def test_envelope_meta_has_request_id_and_utc_timestamp(client):
    meta = client.get("/api/v1/health").get_json()["meta"]
    assert re.fullmatch(r"[0-9a-f]{32}", meta["request_id"])
    assert ISO_UTC.match(meta["timestamp"])


def test_unknown_route_returns_json_404(client):
    res = client.get("/api/v1/does-not-exist")
    assert res.status_code == 404
    body = res.get_json()
    assert body["data"] is None
    assert body["error"]["code"] == "not_found"


def test_wrong_method_returns_json_405(client):
    res = client.post("/api/v1/health")
    assert res.status_code == 405
    assert res.get_json()["error"]["code"] == "method_not_allowed"
