"""Alert messages in each family member's language (docs/language-protocol.md, LG-05, LG-06).

Each kind has an English and a Simplified Chinese text with the same facts. The Chinese texts follow the glossary in
that document: 这不是诊断 for "This is not a diagnosis", never 正常 ("normal"), the same 999 advice.
"""
from __future__ import annotations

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
    for key in ("recordings", "usable"):
        if isinstance(v.get(key), int):
            v[key] = _count(key, v[key], lang)
    return TEXTS[kind][lang].format(nd=NOT_DIAGNOSIS[lang], fast=FAST_ADVICE[lang], **v)
