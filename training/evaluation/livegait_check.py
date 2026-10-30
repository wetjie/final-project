"""docs/livegait-protocol.md: does the camera see real gait asymmetry? (LIVE-GaitNeuroKids, CC BY 4.0, kept local)

    python training/evaluation/livegait_check.py cache [--workers 4]   # production engine on every CP / TD walk video
    python training/evaluation/livegait_check.py score                 # the protocol's questions, run once
"""
from __future__ import annotations

import json
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[1] / "gait_engine"))

ROOT = HERE.parent / "data" / "livegait"
CACHE = ROOT / "engine_cache"
RESULTS = HERE / "results"
NAME = re.compile(r"(?P<code>[PS]\d+)-(?P<date>\d{6})-(?P<phase>\w+?)-GAIT-(?P<trial>\d+)-(?P<cam>LEFT|RIGHT|SAGITTAL)\.MOV$")
CAM_ORDER = {"LEFT": 0, "RIGHT": 1, "SAGITTAL": 2}          # front views first


def videos() -> list[Path]:
    out = [p for g in ("CP", "TD") for p in (ROOT / "VIDEO" / g).rglob("*-GAIT-*.MOV") if NAME.search(p.name)]
    return sorted(out, key=lambda p: (CAM_ORDER[NAME.search(p.name)["cam"]], p.name))


def cache_one(path: Path) -> str:
    out = CACHE / f"{path.stem}.json"
    if out.exists():
        return f"{path.name} cached"
    from gait_engine.config import EngineConfig
    from gait_engine.pipeline import analyse_detailed
    from gait_engine.schemas import DataOrigin
    from gait_engine.video_input import open_video
    cfg = EngineConfig.from_env()
    r = analyse_detailed(lambda: open_video(str(path), cfg.limits), DataOrigin.LOCAL_VIDEO, cfg).result
    q = r.quality
    row = {"file": path.name, "group": path.parts[-3], **NAME.search(path.name).groupdict(),
           "quality_passed": q.passed, "view": q.view, "issues": [i.code for i in q.issues], "fps": q.fps,
           "metrics": {k: m.value for k, m in r.metrics.items()},
           "strides": [[s.side, s.start_s, s.duration_s, s.stance_pct] for s in r.strides]}
    out.write_text(json.dumps(row), encoding="utf-8")
    return f"{path.name}: {'passed ' + str(q.view) if q.passed else 'failed ' + ','.join(row['issues'])}, {len(r.strides)} strides"


def hemiparetic() -> dict[str, str]:
    """CP children with one-sided paresis -> paretic side, from the participant table."""
    import pandas as pd
    t = pd.read_excel(ROOT / "raw" / "PARTICIPANT_CHARACTERISTICS.xlsx", sheet_name="CP")
    out = {}
    for code, path in zip(t["CODE"], t["PATHOLOGY"].fillna("").astype(str)):   # one row has no pathology
        m = re.match(r"\s*(Left|Right) Hemiparesis", path, re.I)
        if m:
            out[str(code).strip()] = m.group(1).lower()
    return out


def imu_stance(code: str, date: str, phase: str, trial: str):
    """IMU stance % per foot (mean over its time-normalised cycles); None if the file is missing."""
    import pandas as pd
    hits = list((ROOT / "analysis" / "ANALYSIS").rglob(f"{code}-{date}-{phase}-GAIT-{trial}_sync_segment.xlsx"))
    if not hits:
        return None
    s = pd.read_excel(hits[0], sheet_name="SEMG", usecols=["Step", "Right_Support", "Left_Support"])
    st = s.groupby("Step")[["Left_Support", "Right_Support"]].mean() * 100
    return {"left": float(st.Left_Support.mean()), "right": float(st.Right_Support.mean())}


def engine_stance(strides) -> dict | None:
    """Mean stance TIME per foot from the engine's strides (stance % x duration); None without both feet."""
    t = {"left": [], "right": []}
    for side, _, dur, pct in strides:
        if pct is not None:
            t[side].append(pct / 100 * dur)
    return None if not t["left"] or not t["right"] else {k: float(np.mean(v)) for k, v in t.items()}


def auc(pos, neg) -> float | None:
    if not pos or not neg:
        return None
    wins = sum((p > n) + 0.5 * (p == n) for p in pos for n in neg)
    return float(wins / (len(pos) * len(neg)))


def step_sym(rows) -> float | None:
    from gait_engine.pooled import pooled_features
    from gait_engine.schemas import StrideRecord
    walks = [[StrideRecord(*s) for s in r["strides"]] for r in rows]
    f = pooled_features(walks) if walks else None
    return None if not f else f.get("step_time_symmetry_ratio")


def imu_asym(rows) -> float | None:
    v = [abs(np.log(r["imu"]["left"] / r["imu"]["right"])) for r in rows if r["cam"] == "LEFT" and r["imu"]]
    return float(np.mean(v)) if v else None


def score():
    from collections import Counter

    from scipy.stats import spearmanr
    hemi = hemiparetic()
    rows = [json.loads(p.read_text()) for p in sorted(CACHE.glob("*.json"))]
    rows = [r for r in rows if r["group"] == "TD" or r["code"] in hemi]
    front = lambda r: r["cam"] in ("LEFT", "RIGHT")                        # noqa: E731
    usable = lambda r: r["quality_passed"] and bool(r["strides"])          # noqa: E731
    for r in rows:
        r["imu"] = imu_stance(r["code"], r["date"], r["phase"], r["trial"])
        r["eng"] = engine_stance(r["strides"]) if usable(r) else None
    rep = {"note": "docs/livegait-protocol.md; children with CP hemiparesis vs typically developing children",
           "videos": len(rows), "children": {"hemiparetic": len({r["code"] for r in rows if r["group"] == "CP"}),
                                             "td": len({r["code"] for r in rows if r["group"] == "TD"})},
           "coverage": {cam: {"videos": sum(r["cam"] == cam for r in rows),
                              "passed": sum(r["cam"] == cam and r["quality_passed"] for r in rows),
                              "engine_view": dict(Counter(str(r["view"]) for r in rows if r["cam"] == cam and r["quality_passed"]))}
                        for cam in CAM_ORDER}}

    # 1. group separation: child level, first session, front walks pooled (like one day)
    child = {}
    for r in rows:
        child.setdefault(r["code"], {"group": r["group"], "sessions": {}})["sessions"].setdefault(r["date"], []).append(r)
    eng, imu, per_child = {"CP": [], "TD": []}, {"CP": [], "TD": []}, []
    for code, c in sorted(child.items()):
        first = c["sessions"][min(c["sessions"])]
        e = step_sym([r for r in first if front(r) and usable(r)])
        i = imu_asym(first)
        per_child.append({"child": code, "group": c["group"], "engine_step_sym": e, "imu_abs_log_stance": i})
        if e is not None:
            eng[c["group"]].append(e)
        if i is not None:
            imu[c["group"]].append(i)
    a = auc(eng["CP"], eng["TD"])
    rep["q1_group"] = {"engine_front_step_sym_auc": a, "children_with_value": {k: len(v) for k, v in eng.items()},
                       "imu_stance_asym_auc_ceiling": auc(imu["CP"], imu["TD"]),
                       "engine_median": {k: float(np.median(v)) if v else None for k, v in eng.items()},
                       "passes": bool(a is not None and a >= 0.70), "children": per_child}

    # 2. agreement per walk: signed stance asymmetry, engine vs IMU; 3. longer-stance side, hemiparetic walks
    rep["q2_agreement"], rep["q3_side"] = {}, {}
    for name, sel in (("front", front), ("sagittal", lambda r: r["cam"] == "SAGITTAL")):
        both = [r for r in rows if sel(r) and r["eng"] and r["imu"]]
        pairs = [(np.log(r["eng"]["left"] / r["eng"]["right"]), np.log(r["imu"]["left"] / r["imu"]["right"])) for r in both]
        rho = float(spearmanr(*zip(*pairs))[0]) if len(pairs) >= 5 else None
        rep["q2_agreement"][name] = {"walks": len(pairs), "spearman_rho": rho, "passes": bool(rho is not None and rho >= 0.5)}
        hits = [(r["eng"]["left"] > r["eng"]["right"]) == (r["imu"]["left"] > r["imu"]["right"]) for r in both if r["group"] == "CP"]
        rep["q3_side"][name] = {"walks": len(hits), "agree": round(float(np.mean(hits)), 3) if hits else None}

    # 4. change between first and last session, hemiparetic children (descriptive)
    changes = []
    for code, c in sorted(child.items()):
        if c["group"] != "CP" or len(c["sessions"]) < 2:
            continue
        a0, a1 = (c["sessions"][d] for d in (min(c["sessions"]), max(c["sessions"])))
        e0, e1 = (step_sym([r for r in s if front(r) and usable(r)]) for s in (a0, a1))
        i0, i1 = imu_asym(a0), imu_asym(a1)
        if None not in (e0, e1, i0, i1):
            changes.append({"child": code, "engine": [e0, e1], "imu": [i0, i1], "same_direction": bool((e1 - e0) * (i1 - i0) > 0)})
    rep["q4_change"] = {"children": len(changes), "same_direction": sum(c["same_direction"] for c in changes), "rows": changes}
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / "livegait_check.json").write_text(json.dumps(rep, indent=1, default=float), encoding="utf-8")
    show = {k: v for k, v in rep.items() if k != "q4_change"}
    show["q1_group"] = {k: v for k, v in rep["q1_group"].items() if k != "children"}
    print(json.dumps(show, indent=1, default=float))
    print("q4:", rep["q4_change"]["same_direction"], "of", rep["q4_change"]["children"], "children changed in the same direction")


def main():
    if sys.argv[1] == "score":
        score()
        return
    if sys.argv[1] == "cache":
        CACHE.mkdir(exist_ok=True)
        workers = int(sys.argv[sys.argv.index("--workers") + 1]) if "--workers" in sys.argv else 4
        vs = videos()
        print(f"{len(vs)} videos", flush=True)
        with ProcessPoolExecutor(workers) as ex:
            for msg in ex.map(cache_one, vs):
                print(msg, flush=True)


if __name__ == "__main__":
    main()
