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

## Status

- **7 Dec 2026 (owner: "翻中文")**: steps 2 and 3 built. `flutter_localizations` added and `intl` pinned to 0.20.2
  (the version it needs; owner's option A). 514 texts in `mobile/lib/l10n/app_en.arb` / `app_zh.arb`; the screens read
  them through `tr` (`mobile/lib/ui/language.dart`), which every screen rebuilds with when the language changes.
  Settings → Language switches at once and sends `language` to `PUT /me/settings` (LG-05 uses it for new alerts).
  Values the app keeps as keys stay English (day labels, metric names, alert groups, camera states, gender, relation)
  and are translated only where shown (`dayText`, `metricWords`, `groupText`, `placeText`, `genderText`,
  `relationText`). `mobile/test/language_test.dart`: same keys in both files, no 正常 / 诊断为 / 中风风险, 这不是诊断 and
  999 kept, Chinese dates with English day keys, 他/她/TA, the Settings switch (6 tests). App suite 366 pass, analyze
  clean.
- **U73 (owner, 14 Dec 2026: "切换语言没有变 ... notice应该变")**: the inbox now follows a later switch.
  - `alerts._notify` keeps each alert's text key and values in `details._text` (`alert_texts.pack`). Dates and times are tagged, so they come back as dates.
  - `GET /notifications` and `POST /notifications/{id}/read` render the message again in the member's current language (`alert_texts.message_in`), with the [Simulated] mark in that language too.
  - `details._text` is not sent to the app.
  - Alerts made before U73 (owner: "部署前的也要") are rebuilt from their details, walk, camera and dedup key (`alerts.text_spec`, `alert_texts.legacy_spec`), so they follow the switch too, in today's wording. On Azure 190 of 206 can be rebuilt; 16 keep their words (2 push tests, 14 offline alerts of deleted cameras).
  - Deployed 14 Dec 2026: Function 02:28 MYT, web app 02:48 MYT.
  - A push already sent stays as it was.
  - Tests: `tests/test_language.py` 5 new, `tests/test_live_fall.py` 1 new, and a check after every test that each alert it made can be rebuilt. Backend 325 passed.
- Still English in Chinese mode: alerts created before the switch and before U73, the gait engine's quality
  sentence on a walk that failed the quality check (`issueMessage`; the short label is Chinese), the sample build's
  made-up data. The login page has no language switch: it uses the last choice on the phone.
- Step 4 (phone screenshots in both languages, a Chinese push) **not done yet**.

