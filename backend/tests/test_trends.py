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
    assert var["daily"] == []                                          # no stride records: nothing to pool
    assert client.get(url + "?metric=foot_angle", headers=user["h"]).status_code == 422
    assert client.get(url + "?days=0", headers=user["h"]).status_code == 422


def test_estimated_distances_are_trended_with_their_status(client, user, elderly, analyzer):
    add(client, user, elderly, analyzer, cycles=6, speed=0.9)
    add(client, user, elderly, analyzer, cycles=6)                    # no height -> unavailable, not a point
    body = client.get(f"/api/v1/elderly/{elderly['id']}/trends?metric=walking_speed", headers=user["h"]).get_json()["data"]
    assert [p["value"] for p in body["points"]] == [0.9] and body["points"][0]["status"] == "estimated"
    assert body["unit"] == "m/s" and body["daily"][0]["cycles"] == 6


def test_variability_and_symmetry_pooled_from_strides(client, user, elderly, analyzer):
    # two short walks on one day; neither alone has 20 strides
    a = [("left", 1.0, 60.0), ("right", 1.1, 62.0)] * 6                 # 12 strides
    b = [("left", 1.2, 60.0), ("right", 1.2, 66.0)] * 5                 # 10 strides
    add(client, user, elderly, analyzer, strides=a)
    add(client, user, elderly, analyzer, strides=b)
    url = f"/api/v1/elderly/{elderly['id']}/trends"
    day = client.get(url + "?metric=stride_time_variability", headers=user["h"]).get_json()["data"]["daily"][0]
    d = [x[1] for x in a + b]
    mean = sum(d) / len(d)
    cv = (sum((x - mean) ** 2 for x in d) / len(d)) ** 0.5 / mean * 100
    assert day["walks"] == 2 and day["cycles"] == 22 and day["reliable"] is True
    assert abs(day["value"] - round(cv, 3)) < 1e-9 and day["pooled_from"] == "strides"
    sym = client.get(url + "?metric=stance_time_symmetry_ratio", headers=user["h"]).get_json()["data"]["daily"][0]
    left = [x[1] * x[2] / 100 for x in a + b if x[0] == "left"]
    right = [x[1] * x[2] / 100 for x in a + b if x[0] == "right"]
    lo, hi = sorted((sum(left) / len(left), sum(right) / len(right)))
    assert abs(sym["value"] - round(hi / lo, 3)) < 1e-9 and sym["reliable"] is True


def test_pooling_reads_each_walk_once_not_once_per_stride(client, user, elderly, analyzer, monkeypatch):
    # 28 Nov 2026 (docs/mobile-performance.md): the baseline request took 0.6-1.7 s because every stride row decoded its
    # analysis' JSON columns again (20,060 decodes). Pooling needs a few numbers per stride and the JSON once per walk.
    import json

    add(client, user, elderly, analyzer, strides=[("left", 1.0, 60.0), ("right", 1.1, 62.0)] * 15)   # 30 strides
    add(client, user, elderly, analyzer, strides=[("left", 1.2, 60.0), ("right", 1.2, 66.0)] * 15)
    url = f"/api/v1/elderly/{elderly['id']}/trends"
    decodes = []
    real = json._default_decoder.decode           # SQLAlchemy holds its own reference to json.loads; count below it
    monkeypatch.setattr(json._default_decoder, "decode", lambda *a, **k: decodes.append(1) or real(*a, **k))
    for metric in ("stride_time_variability", "step_time_symmetry_ratio", "stance_time_symmetry_ratio"):
        decodes.clear()
        assert client.get(url + f"?metric={metric}", headers=user["h"]).status_code == 200
        assert len(decodes) <= 2 * 5, (metric, len(decodes))   # 2 walks x the analysis' 5 JSON columns at most


def test_strides_are_returned_with_the_recording(client, user, elderly, analyzer):
    analyzer.result = fake_result(strides=[("left", 1.0, 61.0), ("right", 1.05, None)])
    rec = client.post(f"/api/v1/elderly/{elderly['id']}/recordings", data=video_upload(),
                      headers=user["h"]).get_json()["data"]
    a = client.get(f"/api/v1/recordings/{rec['id']}", headers=user["h"]).get_json()["data"]["analysis"]
    assert a["strides"] == [{"side": "left", "start_s": 1.0, "duration_s": 1.0, "stance_pct": 61.0},
                            {"side": "right", "start_s": 2.0, "duration_s": 1.05, "stance_pct": None}]


def test_trends_can_be_limited_to_real_or_simulated_walks(client, user, elderly, analyzer):
    """docs/app-issues.md F5: the app's Today's assessment showed a simulated walk's cadence as a real value."""
    analyzer.result = fake_result(cycles=12, cadence=86.0, origin="simulated")
    client.post(f"/api/v1/elderly/{elderly['id']}/recordings", data=video_upload(origin="simulated"), headers=user["h"])
    analyzer.result = fake_result(cycles=12, cadence=100.0, origin="local_video")
    client.post(f"/api/v1/elderly/{elderly['id']}/recordings", data=video_upload(origin="local_video"), headers=user["h"])
    url = f"/api/v1/elderly/{elderly['id']}/trends?metric=cadence"

    def get(q=""):
        return client.get(url + q, headers=user["h"])

    real = get("&simulated=false").get_json()["data"]
    assert [p["value"] for p in real["points"]] == [100.0] and real["daily"][0]["value"] == 100.0
    assert real["simulated_points"] == 0
    sim = get("&simulated=true").get_json()["data"]
    assert [p["value"] for p in sim["points"]] == [86.0] and sim["daily"][0]["value"] == 86.0
    assert len(get().get_json()["data"]["points"]) == 2                 # no filter: both, as before
    assert get("&simulated=maybe").status_code == 422
