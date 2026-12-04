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
    "en": ("If you ever notice sudden face drooping, arm weakness or speech difficulty, call 999 at once: "
           "this system cannot detect those signs."),
    "zh": "如果发现突然脸部下垂、手臂无力或说话困难，请立即拨打 999：本系统无法发现这些迹象。",
}
VIEW = {"en": {"front": "front", "side": "side"}, "zh": {"front": "正面视角", "side": "侧面视角"}}

TEXTS = {
    "gait_change": {
        "en": ("{name}'s walking cadence today ({today:.0f} steps/min over {cycles} cycles) is clearly lower than their "
               "usual range ({mean:.0f} ± {sd:.1f} steps/min over {days} days). A sudden change can have many causes, "
               "such as tiredness, illness, pain or a new medicine. Consider checking in with {name}. {nd} {fast}"),
        "zh": ("{name}今天的步频（{cycles} 个步态周期，每分钟 {today:.0f} 步）明显低于平时的范围（{days} 天，每分钟 "
               "{mean:.0f} ± {sd:.1f} 步）。突然的变化可能有很多原因，例如疲倦、生病、疼痛或新的药物。"
               "建议联系一下{name}。{nd}{fast}"),
    },
    "sway_change": {
        "en": ("On a walk at {time}, {name} moved from side to side much more than in their own usual walks "
               "(experimental measure: score {score:.1f}, their usual walks reach up to {limit:.1f}, over {walks} "
               "earlier walks). Many things can cause this, such as tiredness, dizziness, pain or carrying something. "
               "Consider checking in with {name} now. {nd} {fast}"),
        "zh": ("在 {time} 的一次行走中，{name}左右摇晃的幅度比平时的行走大很多（实验性指标：得分 {score:.1f}，"
               "平时最高 {limit:.1f}，根据之前 {walks} 次行走）。很多原因都可能造成这种情况，例如疲倦、头晕、疼痛"
               "或手上拿着东西。建议现在联系一下{name}。{nd}{fast}"),
    },
    "gait_change_asymmetry": {
        "en": ("{name}'s steps on {date} were more uneven between the left and right foot than usual ({view} view, "
               "experimental): step-time asymmetry {value:.2f} against their usual {mean:.2f} ± {sd:.2f} over {days} "
               "days. A change can have many causes, such as pain, a minor injury or tiredness. Consider checking in "
               "with {name}. {nd} {fast}"),
        "zh": ("{name}在 {date} 的步伐，左右脚比平时更不平均（{view}，实验性）：步时不对称 {value:.2f}，平时为 "
               "{mean:.2f} ± {sd:.2f}（{days} 天）。变化可能有很多原因，例如疼痛、轻微受伤或疲倦。"
               "建议联系一下{name}。{nd}{fast}"),
    },
    "gait_pattern_flag": {
        "en": ("{name}'s walks on {date} ({walks} walks, {strides} strides, {view} view) were flagged by the gait "
               "model: the day's walking-timing pattern looks more like people after a stroke than like healthy adults "
               "of this age. {nd} Other conditions, such as joint pain, give similar patterns. Watch whether it "
               "happens again on other days. {fast}"),
        "zh": ("{name}在 {date} 的行走（{walks} 次行走，{strides} 个步幅，{view}）被步态模型标记：当天的步行节奏模式，"
               "比起同龄的健康成年人，更接近中风后人士的模式。{nd}其他情况，例如关节疼痛，也会出现类似的模式。"
               "请留意其他日子是否再次出现。{fast}"),
    },
    "gait_pattern_flag_repeated": {
        "en": ("{name}'s walks were flagged by the gait model on {flag_days} different days in the last {window} days. "
               "Consider checking in with {name} and, if it continues, with a health professional. {nd} {fast}"),
        "zh": ("在过去 {window} 天里，{name}的行走有 {flag_days} 天被步态模型标记。建议联系一下{name}；"
               "如果持续出现，也可以咨询医疗专业人员。{nd}{fast}"),
    },
    "device_offline": {
        "en": ("The camera '{camera}' for {name} has not been in contact since {time}. Walks are not being monitored "
               "until it reconnects."),
        "zh": "{name}的摄像头「{camera}」自 {time} 起没有联系。重新连接之前，行走不会被监测。",
    },
    # experimental fall alert, shipped below its validation bar on the owner's decision (30 Nov 2026)
    "possible_fall": {
        "en": ("Possible fall: the camera saw {name} lying down at {time} ({at} s into the recording). Check on {name} "
               "now. This alert is experimental: in tests it found about 9 of 10 staged falls and wrongly alerted on "
               "about 3 in 10 other movements, so a fall can be missed. {nd} {fast}"),
        "zh": ("可能跌倒：摄像头在 {time} 看到{name}躺下（录像第 {at} 秒）。请马上联系或去看{name}。这个提醒是实验功能："
               "测试中约 10 次模拟跌倒能发现 9 次，其他动作约每 10 次误报 3 次，所以可能漏掉跌倒。{nd}{fast}"),
    },
    # the same alert from the live check while the camera records (docs/live-fall-protocol.md)
    "possible_fall_live": {
        "en": ("Possible fall, seen live: the camera '{camera}' saw {name} lying down at {time}. Check on {name} now. "
               "This alert is experimental: in tests it found about 9 of 10 staged falls and wrongly alerted on about "
               "3 in 10 other movements, so a fall can be missed. {nd} {fast}"),
        "zh": ("可能跌倒（实时）：摄像头「{camera}」在 {time} 看到{name}躺下。请马上联系或去看{name}。这个提醒是实验功能："
               "测试中约 10 次模拟跌倒能发现 9 次，其他动作约每 10 次误报 3 次，所以可能漏掉跌倒。{nd}{fast}"),
    },
    # the recording of a live possible fall is now in the app (docs/live-fall-protocol.md LF-09)
    "fall_video_ready": {
        "en": "The video of {name}'s possible fall at {time} can now be watched in GaitSafe AI. {nd}",
        "zh": "{name}在 {time} 可能跌倒的录像，现在可以在 GaitSafe AI 里查看。{nd}",
    },
    # the day's walking check as plain information, with or without an alert (owner, 30 Nov 2026)
    "day_result_clear": {
        "en": ("Walking pattern check for {name} on {date}: no flag raised ({walks} walks). This is information only, "
               "not an alert. {nd}"),
        "zh": "{name} {date} 的步态检查：没有标记（{walks} 次行走）。这只是信息，不是警告。{nd}",
    },
    "day_result_flagged": {
        "en": ("Walking pattern check for {name} on {date}: flagged for a closer look ({walks} walks). This is "
               "information only, not an alert: his usual walking has not changed enough for one. {nd}"),
        "zh": "{name} {date} 的步态检查：被标记，建议留意（{walks} 次行走）。这只是信息，不是警告：他平时的走路还没有足够的变化。{nd}",
    },
    "device_online": {
        "en": "The camera '{camera}' for {name} is back in contact since {time}. Walks are being monitored again.",
        "zh": "{name}的摄像头「{camera}」已于 {time} 恢复联系，行走监测已恢复。",
    },
}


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
    return TEXTS[kind][lang].format(nd=NOT_DIAGNOSIS[lang], fast=FAST_ADVICE[lang], **v)
