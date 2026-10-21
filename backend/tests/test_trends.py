"""Trends: measured and estimated values only, daily pooling of short walks (10-cycle reliability rule)."""
from conftest import fake_result, video_upload


def add(client, user, elderly, analyzer, **kw):
    analyzer.result = fake_result(**kw)
    client.post(f"/api/v1/elderly/{elderly['id']}/recordings", data=video_upload(), headers=user["h"])


def test_daily_pooling_and_reliability(client, user, elderly, analyzer):
    add(client, user, elderly, analyzer, cycles=4, cadence=100.0)
    add(client, user, elderly, analyzer, cycles=8, cadence=106.0)
    add(client, user, elderly, analyzer, passed=False)                 # excluded: failed quality
    body = client.get(f"/api/v1/elderly/{elderly['id']}/trends?metric=cadence", headers=user["h"]).get_json()["data"]
    assert body["unit"] == "steps/min" and len(body["points"]) == 2
    day = body["daily"][0]
    assert day["walks"] == 2 and day["cycles"] == 12 and day["reliable"] is True
    assert day["value"] == 104.0                                       # (100*4 + 106*8) / 12
    assert body["simulated_points"] == 2


def test_short_day_is_not_reliable(client, user, elderly, analyzer):
    add(client, user, elderly, analyzer, cycles=4)
    day = client.get(f"/api/v1/elderly/{elderly['id']}/trends", headers=user["h"]).get_json()["data"]["daily"][0]
    assert day["cycles"] == 4 and day["reliable"] is False


def test_unavailable_values_and_point_only_metrics(client, user, elderly, analyzer):
    add(client, user, elderly, analyzer)
    url = f"/api/v1/elderly/{elderly['id']}/trends"
    assert client.get(url + "?metric=step_time", headers=user["h"]).get_json()["data"]["points"] == []   # unavailable
    var = client.get(url + "?metric=stride_time_variability", headers=user["h"]).get_json()["data"]
    assert var["daily"] == []                                          # a CV cannot be pooled
    assert client.get(url + "?metric=foot_angle", headers=user["h"]).status_code == 422
    assert client.get(url + "?days=0", headers=user["h"]).status_code == 422


def test_estimated_distances_are_trended_with_their_status(client, user, elderly, analyzer):
    add(client, user, elderly, analyzer, cycles=6, speed=0.9)
    add(client, user, elderly, analyzer, cycles=6)                    # no height -> unavailable, not a point
    body = client.get(f"/api/v1/elderly/{elderly['id']}/trends?metric=walking_speed", headers=user["h"]).get_json()["data"]
    assert [p["value"] for p in body["points"]] == [0.9] and body["points"][0]["status"] == "estimated"
    assert body["unit"] == "m/s" and body["daily"][0]["cycles"] == 6
