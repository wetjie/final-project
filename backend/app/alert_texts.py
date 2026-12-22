"""Alert messages in each family member's language (docs/language-protocol.md, LG-05, LG-06).

Each kind has an English and a Simplified Chinese text with the same facts. The Chinese texts follow the glossary in
that document: 这不是诊断 for "This is not a diagnosis", never 正常 ("normal"), the same 999 advice.
"""
from __future__ import annotations

import json
from datetime import date, datetime

LANGUAGES = ("en", "zh")
SIMULATED = {"en": "[Simulated] ", "zh": "[模拟] "}
NOT_DIAGNOSIS = {"en": "This is not a diagnosis.", "zh": "这不是诊断。"}
FAST_ADVICE = {
    "en": "Sudden face drooping, arm weakness or slurred speech: call 999.",
    "zh": "如突然脸部下垂、手臂无力或说话不清，请立即拨打 999。",
}
VIEW = {"en": {"front": "front", "side": "side"}, "zh": {"front": "正面视角", "side": "侧面视角"}}

# Owner, 6 Dec 2026: "去掉多余的字，我们面向用户，解释太多了，不能说实验" — short texts, no method words, no test
# figures. Kept for safety: "possible" for falls; "not a diagnosis" and the 999 advice on the walking-pattern flags.
TEXTS = {
    "gait_change": {
        "en": "{name} walked more slowly than usual today ({today:.0f} steps/min, usually about {mean:.0f}). Check in with {name}.",
        "zh": "{name}今天走路比平时慢（每分钟 {today:.0f} 步，平时约 {mean:.0f} 步）。请联系一下{name}。",
    },
    # docs/yellow-walk-plan.md: RUN_LENGTH yellow walks in a row (own range); the metric names in the member's language
    "gait_change_walks": {
        "en": "{name}'s last {walks} walks were different from usual ({metrics}). Check in with {name}.",
        "zh": "{name}最近 {walks} 次走路都和平时不一样（{metrics}）。请联系一下{name}。",
    },
    "sway_change": {
        "en": "{name} swayed from side to side more than usual on a walk at {time}. Check in with {name} now.",
        "zh": "{name}在 {time} 的一次行走中，左右摇晃比平时明显。请现在联系一下{name}。",
    },
    "gait_change_asymmetry": {
        "en": "{name}'s left and right steps were more uneven than usual on {date}. Check in with {name}.",
        "zh": "{name}在 {date} 走路时，左右脚比平时更不平均。请联系一下{name}。",
    },
    "gait_pattern_flag": {
        "en": "{name}'s walking pattern on {date} was flagged. Watch whether it happens again. {nd} {fast}",
        "zh": "{name} {date} 的走路模式被标记，请留意之后是否再出现。{nd}{fast}",
    },
    "gait_pattern_flag_repeated": {
        "en": ("{name}'s walking pattern was flagged on {flag_days} of the last {window} days. Check in with {name}, "
               "and see a doctor if it continues. {nd} {fast}"),
        "zh": "过去 {window} 天里，{name}的走路模式有 {flag_days} 天被标记。请联系一下{name}，持续出现请看医生。{nd}{fast}",
    },
    "device_offline": {
        "en": "Camera '{camera}' for {name} has been offline since {time}. Walks are not being watched.",
        "zh": "{name}的摄像头「{camera}」自 {time} 起离线，暂时无法看到行走。",
    },
    "possible_fall": {
        "en": "Possible fall: {name} was seen lying or sitting on the floor at {time}. Check on {name} now.",
        "zh": "可能跌倒：{time} 看到{name}躺或坐在地上。请马上联系或去看看。",
    },
    "possible_fall_live": {
        "en": "Possible fall: camera '{camera}' sees {name} lying or sitting on the floor at {time}. Check on {name} now.",
        "zh": "可能跌倒：摄像头「{camera}」在 {time} 看到{name}躺或坐在地上。请马上联系或去看看。",
    },
    "fall_video_ready": {
        "en": "The video of {name}'s possible fall at {time} is ready in GaitSafe AI.",
        "zh": "{name} {time} 可能跌倒的录像已可在 GaitSafe AI 查看。",
    },
    # the day's walking check (owner, 30 Nov and 6 Dec 2026): green / yellow / grey, never "normal"
    "day_result_clear": {
        "en": "Walking check for {name} on {date}: no flag raised ({walks} walks).",
        "zh": "{name} {date} 的步态检查：未发现异常（{walks} 次行走）。",
    },
    "day_result_flagged": {
        "en": "Walking check for {name} on {date}: worth watching ({walks} walks).",
        "zh": "{name} {date} 的步态检查：需留意（{walks} 次行走）。",
    },
    # the day against his own usual walking (owner, 21 Dec 2026: one yellow day is enough to tell the family)
    "day_own_slower": {
        "en": "Walking check for {name} on {date}: slower than usual ({walk_count}). Check in with {name}.",
        "zh": "{name} {date} 的步态检查：走得比平时慢（{walk_count}），请留意。",
    },
    "day_own_uneven": {
        "en": "Walking check for {name} on {date}: left and right steps more uneven than usual ({walk_count}). Check in with {name}.",
        "zh": "{name} {date} 的步态检查：左右脚比平时更不平均（{walk_count}），请留意。",
    },
    "day_own_usual": {
        "en": "Walking check for {name} on {date}: inside {name}'s usual range ({walk_count}).",
        "zh": "{name} {date} 的步态检查：在平时的范围内（{walk_count}）。",
    },
    "day_none_recorded": {
        "en": "No walks were recorded for {name} on {date}. Check that the camera is on and can see the walking area.",
        "zh": "{name} {date} 没有录到行走。请确认摄像头已打开，并能看到走路的地方。",
    },
    "day_none_usable": {
        "en": "{recordings} for {name} on {date}, but none could be checked ({reason}).",
        "zh": "{name} {date} 有{recordings}，但都无法检查（{reason}）。",
    },
    "day_too_few": {
        "en": "Not enough walking for {name} on {date} to give a result ({usable}).",
        "zh": "{name} {date} 的行走不够，无法得出结果（{usable}）。",
    },
    "device_online": {
        "en": "Camera '{camera}' for {name} is back online since {time}.",
        "zh": "{name}的摄像头「{camera}」已于 {time} 恢复连接。",
    },
}


# why a recording could not be used, in plain words (quality codes of the engine, error codes of the upload)
REASON = {
    "en": {"too_dark": "too dark", "no_person": "no one seen", "upload_incomplete": "upload not finished",
           "unsupported_view": "walking direction not usable", "multiple_people": "more than one person in view",
           "low_pose_coverage": "body not seen clearly", "low_frame_rate": "too few frames",
           "analysis_error": "analysis failed", "other": "other reasons"},
    "zh": {"too_dark": "太暗", "no_person": "没看到人", "upload_incomplete": "上传没完成",
           "unsupported_view": "行走方向不适用", "multiple_people": "画面里不止一个人",
           "low_pose_coverage": "身体没看清楚", "low_frame_rate": "帧数太少",
           "analysis_error": "分析失败", "other": "其他原因"},
}


METRIC = {
    "en": {"cadence": "pace", "stride_time": "stride time", "step_time": "step time",
           "stance_pct_left": "left foot on the ground", "stance_pct_right": "right foot on the ground"},
    "zh": {"cadence": "步频", "stride_time": "跨步时间", "step_time": "单步时间",
           "stance_pct_left": "左脚着地时间", "stance_pct_right": "右脚着地时间"},
}


def _count(key: str, n: int, lang: str) -> str:
    if lang == "zh":
        return f"{n} 段录像" if key == "recordings" else f"{n} 次可用的行走"
    noun = "recording" if key == "recordings" else "usable walk"
    return f"{n} {noun}" + ("" if n == 1 else "s")


def _when(value, lang: str) -> str:
    """Dates and local times in the member's language; strings pass through."""
    if isinstance(value, datetime):
        return value.strftime("%d %b %H:%M") if lang == "en" else f"{value.month}月{value.day}日 {value:%H:%M}"
    if isinstance(value, date):
        return value.strftime("%d %b") if lang == "en" else f"{value.month}月{value.day}日"
    return value


def language(member) -> str:
    setting = getattr(member, "setting", None)
    lang = getattr(setting, "language", None)
    return lang if lang in LANGUAGES else "en"


def render(kind: str, lang: str, **values) -> str:
    lang = lang if lang in LANGUAGES else "en"
    v = {k: _when(x, lang) for k, x in values.items()}
    if "view" in v:
        v["view"] = VIEW[lang].get(v["view"], v["view"])
    if "reason" in v:
        v["reason"] = REASON[lang].get(v["reason"], REASON[lang]["other"])
    if isinstance(v.get("metrics"), list):
        v["metrics"] = ("、" if lang == "zh" else ", ").join(METRIC[lang].get(m, m) for m in v["metrics"])
    if isinstance(v.get("walks"), int):
        v["walk_count"] = f"{v['walks']} 次行走" if lang == "zh" else f"{v['walks']} walk" + "s" * (v["walks"] != 1)
    for key in ("recordings", "usable"):
        if isinstance(v.get(key), int):
            v[key] = _count(key, v[key], lang)
    return TEXTS[kind][lang].format(nd=NOT_DIAGNOSIS[lang], fast=FAST_ADVICE[lang], **v)


# U73 (owner, 14 Dec 2026: "切换语言没有变 ... notice应该变"): each notification keeps its text key and values, so the
# inbox shows it in the language the member uses now, not only the one they used when it was made.
TEXT_KEY = "_text"


def pack(kind: str, values: dict) -> dict | None:
    """The text key and values as JSON, or None when a value cannot be kept (the stored words are used then)."""
    out = {}
    for k, v in values.items():
        if isinstance(v, datetime):
            out[k] = {"$dt": v.isoformat()}
        elif isinstance(v, date):
            out[k] = {"$d": v.isoformat()}
        else:
            out[k] = v
    try:
        json.dumps(out)
    except (TypeError, ValueError):
        return None
    return {"kind": kind, "values": out}


def _unpack(values: dict) -> dict:
    def one(v):
        if isinstance(v, dict) and "$dt" in v:
            return datetime.fromisoformat(v["$dt"])
        if isinstance(v, dict) and "$d" in v:
            return date.fromisoformat(v["$d"])
        return v
    return {k: one(v) for k, v in values.items()}


def unpack(spec) -> dict | None:
    """A stored text key (`details._text`) as {kind, values} with its dates back, or None."""
    if not isinstance(spec, dict) or spec.get("kind") not in TEXTS:
        return None
    return {"kind": spec["kind"], "values": _unpack(spec.get("values") or {})}


def legacy_spec(dedup_key: str, details: dict | None, created_at, captured_at, camera, name, to_local,
                day_cases: dict) -> dict | None:
    """The text key and values of an alert made before U73 (no `details._text`), rebuilt from what it stored: its
    details, its dedup key (which starts with the text key and ends with the day), the walk's capture time, the
    camera's name and the person's name. None when it cannot be rebuilt (it keeps its stored words then).
    `to_local` turns a UTC time into local time, as the alert rules did."""
    d = details or {}
    kind = (dedup_key or "").split(":", 1)[0]
    v = {"name": name}
    try:
        if kind == "gait_change" and "today" in d.get("baseline", {}):
            v.update(today=d["baseline"]["today"]["value"], mean=d["baseline"]["mean"])
        elif kind == "gait_change_walks":
            v.update(walks=len(d["walks"]), metrics=sorted({m["metric"] for m in d["attention"]["metrics"]}))
        elif kind == "gait_change_asymmetry":
            v.update(date=date.fromisoformat(dedup_key.rsplit(":", 1)[1]))
        elif kind in ("sway_change", "possible_fall", "fall_video_ready") and captured_at is not None:
            v.update(time=to_local(captured_at))
        elif kind == "possible_fall_live" and camera is not None:
            v.update(time=to_local(created_at), camera=camera)
        elif kind == "day_result" and d.get("case") in day_cases:
            kind = day_cases[d["case"]]
            v.update(date=date.fromisoformat(d["date"]), recordings=d["recordings"], usable=d["usable"],
                     reason=d.get("reason") or "other")
        elif kind == "day_result" and "walks" in d:
            kind = {"flagged": "day_result_flagged", "usual": "day_own_usual", "different": (
                "day_own_slower" if "cadence" in d.get("metrics", []) else "day_own_uneven")
                    }.get(d["outcome"], "day_result_clear")
            v.update(date=date.fromisoformat(d["date"]), walks=d["walks"])
        elif kind == "gait_pattern_flag":
            v.update(date=date.fromisoformat(d["date"]), walks=d["walks"], strides=d["strides"], view=d["view"])
        elif kind == "gait_pattern_flag_repeated":
            v.update(flag_days=len(d["flag_days"]), window=d["window_days"])
        elif kind == "device_offline" and camera is not None:
            v.update(time=to_local(datetime.fromisoformat(d["last_seen_at"])), camera=camera)
        elif kind == "device_online" and camera is not None:
            v.update(time=to_local(created_at), camera=camera)
        else:
            return None
    except (KeyError, TypeError, ValueError, AttributeError):
        return None
    return {"kind": kind, "values": v} if kind in TEXTS else None


def message_in(stored: str, spec: dict | None, simulated: bool, lang: str) -> str:
    """The notification's message in `lang` from its text key ({kind, values}); the stored words when there is
    none or it cannot be rendered."""
    if not spec or spec.get("kind") not in TEXTS:
        return stored
    lang = lang if lang in LANGUAGES else "en"
    try:
        return (SIMULATED[lang] if simulated else "") + render(spec["kind"], lang, **spec["values"])
    except (KeyError, ValueError, TypeError, IndexError):
        return stored
