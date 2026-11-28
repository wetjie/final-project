# App drawing speed on the test phone (20 Nov 2026)

Owner: the app felt laggy on the phone ("为什么用app时会卡顿，不顺"), also in a profile build (near release speed).

## Measurement

Phone: OPPO A93 (CPH2121), Android 12, MediaTek MT6779 (PowerVR GPU). Profile build of `lib/main_live.dart`, connected
to the development backend. Per-frame times were read from the app's own VM timeline (`getVMTimeline`, Embedder and Dart
streams): UI thread = `Frame` (build, layout, paint in Dart), raster thread = `Rasterizer::DoDraw` (drawing on the GPU).
A frame has to finish within 16.7 ms for 60 frames per second.

- Free use by the owner, 90 s (Impeller): UI median 0.0 ms, 3 of 656 over 16.7 ms; raster median 47.5 ms, 93 % over.
- Scripted run, same for every renderer: tap the four tabs in turn, 3 rounds, 1.5 s apart, timeline over 22 s.

| Renderer | Raster median | 90th percentile | Raster events over 16.7 ms | Frames drawn |
| --- | --- | --- | --- | --- |
| Impeller (Flutter default; fell back from Vulkan to OpenGLES on this phone) | 42.5 ms | 72.4 ms | 89 % | 110 |
| Skia (`--ez enable-impeller false` at launch) | 16.3 ms | 20.7 ms | 41 % | 207 |
| Skia (`EnableImpeller=false` in the manifest) | 9.9 ms | 15.5 ms | 7 % | 213 |

The UI thread stayed under 7 ms in every run, so the app's Dart code is not the cause; drawing is. The two Skia runs
differ (16.3 vs 9.9 ms), so single runs vary, but both are far below Impeller here.

## Change

`AndroidManifest.xml` sets `io.flutter.embedding.android.EnableImpeller` to `false` (Flutter 3.44 still reads it and logs
that the opt-out is deprecated). `test/android_manifest_test.dart` checks it. When Flutter is upgraded, check the switch
still exists and measure again; when it is removed, Impeller comes back on this phone.

Not measured: other phones, release builds, iOS.

## Whole-app speed (28 Nov 2026; recorded first, nothing changed yet)

Owner: "现在首要目标提升速度 … 整个app的速度，可以查查别人为什么不卡".

### Server time per request (measured)

Development database on the PC, owner's profile, Flask test client (no network), median of 3 runs
(scratchpad `endpoint_timing.py`, `prof_baseline.py`):

| Request the app makes when it opens | Median ms | Max ms | Size KB |
| --- | --- | --- | --- |
| baseline (front) | 626 | 1678 | 1.5 |
| trend step_time_symmetry_ratio, 90 days | 181 | 234 | 45.0 |
| trend stride_time_variability, 90 days | 147 | 193 | 1.2 |
| recordings (100) | 91 | 195 | 43.7 |
| the 7 other trends, 90 days | 15-19 each | ≤ 63 | 37-54 each |
| people, person, devices, settings, notifications, day assessments | 2-9 each | ≤ 12 | 0.2-10 |

All requests one after another: 1192 ms. The app sends them side by side, so the slowest (baseline) sets the time.
About 500 KB is sent per opening; 9 trends are about 400 KB of it.

Causes, from the profile:
- **baseline and the two slow trends**: `app/daily.py` `_pooled_from_strides` loads one row per stride with its whole
  `GaitAnalysis`, and SQLAlchemy decodes the analysis' five JSON columns again for every stride row: 20,060 JSON
  decodes for one baseline request (0.46 of 1.13 s). Pooling needs only a few numbers per stride and, for variability,
  `steady_strides` once per walk.
- **trend size**: each trend also lists every walk (`points`, with a note text per walk); the connected app uses only
  the daily values.

### What the app waits for (read from the code, not timed on the phone this time)

- Opening: token refresh → `/me` → `/elderly` one after another (plus one request per person when there are
  several), then the 7 first-screen requests, then the screen. Nothing is kept on the phone, so every opening shows a
  spinner until the server has answered.
- Fonts: Figtree comes from `google_fonts` at run time (not bundled), so after each install the text waits for, or
  changes when, the font is downloaded, and needs the internet.
- Drawing was fixed on 20 Nov (Skia; see above).

### What fast apps do (sources)

- Show what was loaded last time at once and refresh behind it; the phone's copy is what the screens read (Android
  "Build an offline-first app", developer.android.com/topic/architecture/data-layer/offline-first).
- Start fast: Android vitals counts a cold start of 5 s or more as excessive (developer.android.com/topic/performance/vitals/launch-time).
- Keep `build()` cheap and rebuild only the part that changed (docs.flutter.dev/perf/best-practices).
- Bundle fonts so they are not fetched at run time (pub.dev/packages/google_fonts).
- Send only what the screen uses.

### Changes made (28 Nov 2026, owner's choice of three)

1. **Pooling reads each walk once** (`backend/app/daily.py` `_pooled_from_strides`): stride rows carry only the
   walk's id, time and analysis id; for variability the analyses' view and steady strides are read once per walk.
   Test `tests/test_trends.py::test_pooling_reads_each_walk_once_not_once_per_stride` (failed first: 182 JSON decodes
   for 2 walks). On the development database every pooled daily value (266 series, 420 days, all views, simulated or
   not, and both baselines) is identical before and after. Server time, same method as above: baseline 626 -> 165 ms,
   symmetry trend 181 -> 49 ms, variability trend 147 -> 27 ms; all opening requests one after another 1192 -> 483 ms.
2. **Fonts ship with the app** (`mobile/google_fonts/`, Figtree Regular-ExtraBold and Noto Sans Regular-Bold, the
   files google_fonts downloads, hashes checked; SIL OFL 1.1; `THIRD_PARTY_NOTICES.md`); runtime fetching is off.
   APK 53.7 -> 57.7 MB. Test `test/bundled_fonts_test.dart`.
3. **The last data is kept on the phone** (`lib/src/api/response_cache.dart`, `path_provider` 2.1.6 as a direct
   dependency, owner's approval): the answers of GET requests, written after each full load, in the app's private
   storage, cleared when signing in or out. With a stored sign-in the app opens straight from them (no request), Home
   says "Updating… showing data from HH:mm" (or "Could not update" when the server cannot be reached), and the
   sign-in check and a full load run behind; if the server no longer accepts the sign-in, the login page replaces
   it. The member and the people are now fetched side by side. A walk opened before shows at once. Tests
   `test/response_cache_test.dart`, `test/live_load_test.dart`, `test/home_today_test.dart`.

Not yet measured on the phone (no adb connection on 28 Nov evening).

### Azure (28 Nov 2026, B1 + MySQL B1ms, after change 1)

Measured from the PC over the owner's phone hotspot (scratchpad `azure_timing.py`; a 15-minute access token signed
with the web app's key, GET only), median of 3:

| Request | Azure ms | PC (server only) ms |
| --- | --- | --- |
| me, people, person, settings | 64-67 | 2 |
| recordings (100) | 661 | 91-104 |
| baseline | 707 | 165 |
| trends, 90 days | 178-520 | 15-49 |
| notifications, devices, day assessments | 78-99 | 4-9 |

The first-screen requests sent side by side took 2.9-3.1 s (more than one after another: one core, one worker).

Two causes besides the single core:
- **Lost connections**: from this hotspot about 1 in 5 new connections to the Azure front end (20.17.121.1) got no
  answer and failed after 21 s, also one at a time (9 tries: 2 failed); 9 connections to Google at once all worked.
  An app request that meets one waits up to its 20 s timeout. Not tested from another network.
- **Many small database queries**: the recordings list runs 206 queries for 100 walks (two per walk, loaded one by
  one); on Azure each is a round trip to MySQL. The other opening requests run 2-11.

Azure Functions would take the walk analysis off the web app's core; nothing above points to the analysis (none was
running), so it is not indicated by these measurements.

### Two more changes (28 Nov 2026, owner's choice)

4. **The walk list loads its analyses together** (`backend/app/api/recordings.py`, `selectinload`): 206 -> 8 queries
   for 100 walks. Test `tests/test_recordings.py::test_list_reads_the_walks_in_a_few_queries` (failed first: 18
   queries for 6 walks). All 325 walk summaries on the development database are identical. PC: 83 -> 13 ms (median
   of 5, list only).
5. **The app gives up a silent connection after 5 s and reads once more** (`lib/src/api/api_client.dart`,
   `http_client_io.dart`): only GET requests are repeated, never a change. Tests in `test/api_client_test.dart`.

Azure after changes 1 and 4 (same script; the network delay to Azure was 44-79 ms per connection):

| Request | 22:20 (change 1) | 22:50 (changes 1 + 4) |
| --- | --- | --- |
| recordings (100) | 661 ms | 185 ms |
| baseline | 707 ms | 718 ms |
| trends, 90 days | 178-520 ms | 127-290 ms |
| first-screen requests side by side | 2.9-3.1 s | 1.8-2.0 s |

A run at 22:45, just after the restart, was about twice as slow for every request (also the simplest), so single
runs vary. In one side-by-side round of the trends one request got HTTP 502 from Azure. The baseline is now the
slowest request on Azure (11 queries; `metric_rows` still reads each walk's whole analysis per metric).

### Baseline (28 Nov 2026, owner: "再改 baseline")

6. **The baseline reads the strides once** (`app/daily.py` `stride_rows`, `app/alerts.py` `baseline_since` and the
   `since` / `strides` arguments, `app/api/baseline.py`): the four stride-pooled metrics share one read instead of four,
   and `metric_rows` loads the analysis without its JSON columns (callers read only cycles and view). Test
   `tests/test_home_baseline.py::test_baseline_reads_the_strides_once_and_no_analysis_json` (failed first: 4 reads).
   On the development database all 266 daily series and both baselines per person are identical to the snapshot
   taken before any change that evening, and the endpoint's way (shared `since` and strides) gives the same 14
   baselines. PC: baseline 165 -> 108 ms, walk list 104 -> 20 ms, all opening requests one after another
   483 -> 272 ms (1192 ms before the first change). Backend tests: 191 passed.

Azure, 23:05, once five health checks in a row answered under 0.25 s: baseline 479 ms (707-718 ms before this
change), walk list 527 ms, trends 120-290 ms, first-screen requests side by side 1.3-2.2 s. The same run also put
the simplest requests at 71-232 ms (61-74 ms at 22:50), so on Azure one run varies by two to four times and these
numbers are not a clean before/after; the PC numbers are. A run at 22:58, during the restart after deploying, took
6.5 s for the walk list and then lost its connection.

### On the phone (28 Nov 2026, 23:2x, OPPO A93, Azure build, phone and PC on the "OPPO A96" hotspot)

A temporary timing build (lines printed at each step from the start of `main()`; removed afterwards, not committed),
the app closed and opened from the PC five times with a stored sign-in and kept data:

| Step | Time from the start of the app's code |
| --- | --- |
| Android's first frame (`am start -W` TotalTime) | 406-528 ms (whole launch) |
| Screens shown from the kept data | 139-183 ms |
| Sign-in checked with Azure | 2.1 s and 6.2 s in 2 runs; **failed at 5.2 s in 3 runs** (no connection within 5 s) |
| Fresh first screens / trends (when the sign-in check worked) | +1.0-4.1 s / +0.9-1.8 s more |

When the check fails, Home keeps the kept data and says "Could not update". Cause, measured the same evening: from
the phone 25 % of pings to the Azure front end were lost (round trip 36-533 ms, mean 203 ms) and only 1 of 12 plain
HTTP requests to it answered, while pings to the hotspot lost none and the PC on the same hotspot reached Azure 12 of
12 times. So the remaining wait is the phone's network path to Azure, not the app or the server. The sign-in check
(`POST /auth/refresh`) is not repeated after a failed connection: refresh tokens work once, and a request that
reached the server would sign the member out if sent again.

### Speed test on the phone (28 Nov 2026, 23:30-23:45, Azure build, phone on the "OPPO A96" hotspot)

Timing build as above (not committed), every action driven from the PC:

| Action | Times measured |
| --- | --- |
| Open: screens from the kept data | 136-161 ms (5 of 5) |
| Open: sign-in checked with Azure | 0.7-0.9 s (3 of 5); no connection within 5 s (2 of 5: "Could not update") |
| Open: fresh data on screen | 2.6, 7.1, 7.7 s |
| Pull-to-refresh, all data | 2.0, 3.9, 7.0, 11.0 s |
| Walk detail, first one opened | 8.3 s (a new connection to Azure) |
| Walk detail, next three | 72-112 ms |
| Year trends (9 metrics, 365 days) | 5.4, 5.2 s |

Everything the phone does by itself takes under 0.2 s; everything that waits for Azure takes 2-11 s and depends on
the connection (25 % packet loss on this path, see above). Side findings: a failed upload has no analysis, so its
walk page is fetched again each time instead of shown from the kept data; and the year chart's start date reads
"30 Nov 2025" for a range shown as one year.

Incident during this test: a first, unguarded driver script tapped fixed screen positions; two Back presses left the
app, and its later taps landed in the phone's Settings, developer options, Google settings, Google Family group,
Google account and Help pages and the phone dialer (23:36-23:38, from the phone's activity log). No call was made
(call log: newest call 27 Nov). Whether a setting was changed on those pages is not known; the owner was told. The
rest of the test used a guarded script that touches the phone only while GaitSafe is in front.
