# Chinese language (written 20 Nov 2026, before it is built)

Owner: "加入中文语言". Owner's choices (20 Nov 2026): Chinese covers the app screens **and** the alerts and push
notifications; the language is chosen **by hand only** (English by default, changed in Profile → Settings); Flutter's own
`flutter_localizations` (part of the Flutter SDK) may be added.

## Requirements

| ID | Requirement | Acceptance |
| --- | --- | --- |
| LG-01 | The app shall offer English and Simplified Chinese, English by default, chosen by hand in Settings. | Given a new install, the app is in English; when Chinese is chosen in Settings, every screen shows Chinese at once. |
| LG-02 | The chosen language shall be kept on the phone and on the account. | After restarting the app, and on the login page, the last choice is used; `GET /me/settings` returns it. |
| LG-03 | The app's own texts (titles, buttons, labels, explanations, empty states, errors) shall come from translation files, en and zh, with the same keys. | A test fails if a key is missing in either file. |
| LG-04 | Dates and times shall be shown in the chosen language, while every internal key that matches days stays language-independent. | With Chinese chosen, days show as Chinese dates and the day lists, walks and colours are the same as in English (test). |
| LG-05 | New alerts shall be written in each family member's language: the inbox message and the push title and text. | A member with `zh` gets the Chinese message and push; a member with `en` the English one, for the same alert (test). |
| LG-06 | The medical-safety wording shall hold in Chinese: never say normal, never diagnose, predict or exclude stroke; keep "This is not a diagnosis" (这不是诊断) and the 999 advice in every alert and push that has them in English. | Tests check each Chinese alert and push text for 这不是诊断 and for none of 正常 / 诊断为 / 中风风险; simulated ones start with [模拟]. |

Not in scope: other languages, translating alerts created before the change (they stay in English), translating
measurement values or the engine's own reason codes beyond the texts the app shows.

## Glossary (fixed wording)

| English | Chinese |
| --- | --- |
| This is not a diagnosis. | 这不是诊断。 |
| no flag raised / nothing flagged | 未发现需要注意的地方 (never 正常) |
| flagged | 被标记 |
| [Simulated] | [模拟] |
| abnormal-gait awareness | 异常步态提醒 |
| If you ever notice sudden face drooping, arm weakness or speech difficulty, call 999 at once: this system cannot detect those signs. | 如果发现突然脸部下垂、手臂无力或说话困难，请立即拨打 999：本系统无法发现这些迹象。 |

## Plan

1. Backend: `settings.language` (`en` / `zh`, default `en`, migration after `d1f6b3a8c902`), `PUT /me/settings`
   accepts it; alert messages and push texts in both languages, chosen per member. Tests.
2. App: `flutter_localizations` and ARB files (`lib/l10n/`), the language switch in Settings, kept on the phone and
   sent to the account. Tests.
3. App: every screen's text moved to the ARB files, Chinese dates. Tests and a check that both files have the same keys.
4. Check on the phone (screenshots in both languages) and a Chinese push.
