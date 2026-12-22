# GaitSafe AI app: design decisions (Milestone 6)

> History: these are the decisions for the first screens (October 2026). They were replaced by the design in `lib/ui/` and removed on 22 December 2026, so the files and tests named below no longer exist.

The app follows the look of the owner's FYP1 prototype (GaitSafe AI, report chapter 5), because the examiners compare the final system with the report. The prototype's screens showed made-up values. These screens show only what `/api/v1` returns, and they keep the medical-safety rules.

## History

1. **First version (23 Oct 2026)**: a new design built with two design skills, ui-ux-pro-max and frontend-design: rows with rules, Atkinson Hyperlegible, a 24-hour walk strip. The owner judged it cluttered and without character: disclaimers on every screen, a Simulated tag on every row, technical notes at the top level, and every section at the same weight.
2. **Second version (24 Oct 2026)**: the prototype's visual language, rebuilt on real data. The owner chose to keep the prototype's name and logo, GaitSafe AI.
3. **This version (24 Oct 2026)**: the owner still found it cluttered and plain, and asked for the design of well-known phone apps. The brand (blue, logo, four tabs) stays; the structure follows these apps' published patterns (see below).

## Taken from the prototype (second version; the third pass below keeps the brand, blue, logo and four tabs, and replaces the waves, shadows, tiles and pill bar)

- Sapphire blue `#003C90` and teal `#006B5F`.
- A pale blue gradient page with two soft waves.
- White cards with a 20 px radius, a hairline border and a soft shadow.
- Grey stat tiles with big numbers.
- The status banner with a tick in a circle ("NO ALERT TODAY").
- The ring, the trend card (measurement menu, Week / Month / Year), and the dark average card.
- The alert cards with a coloured left edge.
- The Profile layout: avatar, monitored elder, device status, settings, log out.
- Four tabs (Home, Analysis, Notifications, Profile) and the pill navigation bar.
- The login card on a lavender page, with the logo and the tagline.

## Changed from the prototype, and why

| Prototype | Now | Reason |
| --- | --- | --- |
| "18% LOW RISK" ring, risk trend | Outcome badge ("No flag raised" / "Flagged for a closer look") plus a ring of today's gait cycles out of the 10 a reliable day needs | No risk score or percentage without a validated model; the ring now shows something real |
| "High Stroke Risk", "Risk Score 72%", red "CRITICAL ALERT" | "Walk flagged" / "Cadence lower than usual" in amber, "WORTH A LOOK" | A flag is a prompt to look, not an emergency. Red is kept for the 999 advice |
| Video playback | The walk's measurements | Videos are deleted after analysis (privacy) |
| Avg speed, stride length, step width, balance tiles | Cadence and stride time (measured); distances only inside the walk, marked Estimated | One uncalibrated camera cannot measure metres; "balance" is not measured |
| "Stroke Risk Level" bar, "4% Improvement" | Removed; the average card shows how many reliable days it uses | No judgement of better or worse |
| Trend "Baseline" line | The person's real baseline mean, drawn only when all points share one view and real/simulated origin | The baseline is defined per view and origin (docs/m8-protocol.md) |
| Camera / Sensor "Online" | The camera's real status: online, offline, not connected yet | Computed by the server from real contact only |
| Alert threshold, Email reports, Remember me, Forgot password | Not shown | The rules are fixed design choices; there is no email or reset flow on the server; tokens are always kept |
| Green `#1A853C` banner text | `#166534` | `#1A853C` on the banner background is 4.0:1; it must reach 4.5:1 |

## Kept from the first version

- Medical-safety wording and its test (`lib/src/labels.dart`, `test/labels_test.dart`).
- "No flag raised" is shown in a neutral blue-grey, never green.
- Measured / Estimated / Not available on every metric, with the engine's note under it.
- The front-view note on every front walk.
- Contrast checked by `test/contrast_test.dart`.

## Less clutter

- One small line, "Awareness only, not a diagnosis. About these results", opens a sheet with the full text and the FAST advice. The red 999 box appears in full only on flagged walks and gait alerts.
- Simulated data: one dashed banner at the top of Home, and the dashed tag on each walk's detail, each alert and each camera. The list rows just say "simulated".
- Each walk shows 4 key numbers in tiles. All 12 measurements and their notes are folded under one row.

## Not done

- Dark mode: the prototype is light only, and so is this version.
- The prototype's loading animation (`yeah.gif`) is not used. Its source and licence are not recorded.

## Third pass: patterns from well-known health apps

What made the second version look cluttered, and the pattern that replaced it:

| Problem | Pattern used now | From |
| --- | --- | --- |
| Boxes inside boxes: grey tiles in white cards, banners with borders and shadows | Flat grey page; white cards with no border or shadow; no nested tiles | Apple Health, iOS grouped lists |
| Every card built differently | One card anatomy: coloured icon and category name, time on the right, one big value with unit, one grey caption, optional 7-day sparkline | Apple Health summary |
| No focal point | One hero card on Home: walks today (48 pt), alert status, ring of today's gait cycles; everything else is quiet | Oura, Google Fit |
| Many sizes, weights and uppercase labels | Four sizes (32 large title, 20 section, 16 body, 13 caption); sentence case | Apple HIG large titles |
| Lists of mixed cards (Profile, alerts, measurements) | Grouped lists: rounded-square coloured icon, title, subtitle, value on the right, chevron, inset dividers | iOS Settings |
| Heavy pill navigation bar | Plain tab bar: icon and label, tinted when selected, hairline on top | iOS / Android system tab bars |
| Material segmented button with square corners | Rounded grey track with a sliding white pill | iOS segmented control |
| A dark "average" card beside the chart | The average shown big above the chart in the same card, baseline as a dashed indigo line | Apple Health trends |

One colour per category (walking blue, baseline indigo, camera green, flag amber), each checked at 4.5:1 or more in `test/contrast_test.dart`. Simulated data: one quiet line on Home, the word "simulated" in rows, the dashed tag on details.

These are design conventions of those apps, used from general knowledge; no screenshots or assets of them were copied.
