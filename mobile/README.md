# GaitSafe AI family app (Flutter, Milestone 6)

The family side of Papa Go, named and styled after the owner's FYP1 prototype (GaitSafe AI). It shows a relative's analysed walks, trends, personal baseline (M8), alerts and cameras, all from `/api/v1` (`docs/api.md`). It holds no sample data. Design decisions, and what changed from the prototype and why, are in [DESIGN.md](DESIGN.md).

> Abnormal-gait awareness only. It does not diagnose, predict or rule out a stroke.

## Screens

| Tab | Shows | API |
| --- | --- | --- |
| Home | "No alert today" or today's alerts, the latest walk (outcome and a ring of today's gait cycles out of 10), today's walks, cadence and stride time, cadence against the usual, camera status | `/recordings`, `/trends`, `/baseline`, `/notifications`, `/devices` |
| Analysis | Trend card per metric (Week / Month / Year) with the personal baseline line; period average; today against the usual (side or front, real or simulated); all walks; upload a video | `/trends`, `/baseline`, `/recordings` |
| Notifications | Alert cards with unread marks; detail with time, person, message, push status and a link to the walk | `/notifications` |
| Profile | You, the monitored elder, device status, settings (phone notifications, sharing, add a person, upload), log out | `/me`, `/elderly`, `/devices` |

A walk's detail screen shows the outcome, 4 key measurements, all measurements with Measured / Estimated / Not available and the engine's note (folded), and the server's reasons and disclaimer. Simulated data is marked with a dashed tag; front-view walks carry the front-view note.

## Run

The server address is set at build time, never in the code:

```
flutter run --dart-define=API_BASE_URL=http://<server>:5000/api/v1
```

Without it the app shows a message instead of guessing an address.

On Windows the Flutter SDK is in a folder whose name has a space (`fyp prototype`). `flutter test` and `flutter build` then fail in a native-assets hook. Call the SDK by its short path instead (`C:\Users\<you>\Desktop\FYPPRO~1\flutter\bin\flutter.bat`).

### Flutter web against a local backend (how M6 was checked)

The web build runs in a browser, so the backend has to allow its origin with CORS. That is off unless `CORS_ORIGINS` is set:

```
cd backend && set CORS_ORIGINS=http://localhost:8080&& ..\.venv\Scripts\python.exe -m flask --app wsgi run --port 5000
cd mobile && flutter build web --dart-define=API_BASE_URL=http://127.0.0.1:5000/api/v1
..\.venv\Scripts\python.exe -m http.server 8080 --bind 127.0.0.1 --directory build\web
```

The Android app does not need CORS.

## Tests

```
flutter analyze
flutter test
```

- `api_client_test.dart`:
  - envelope and error parsing;
  - one shared token refresh for parallel calls (refresh tokens work once);
  - lost session;
  - offline and non-JSON replies;
  - pagination meta.
- `labels_test.dart`: the medical-safety wording rules, and that every engine metric has a label.
- `contrast_test.dart`: every text colour reaches WCAG 4.5:1 on its backgrounds (light theme only, like the prototype).
- `walk_detail_test.dart`:
  - a side-view walk shows its outcome, key numbers, measurement labels and server disclaimer, and no 999 box;
  - a flagged front-view simulated walk keeps the front note, the Simulated tag and the 999 advice;
  - an unusable video shows the quality reasons and no assessment.

## Not done yet

- **Push notifications** (Firebase): not configured, so `push_status` stays `not_configured`. The app says that alerts appear in the Notifications tab.
- **Android**: run on the emulator only (`flutter build apk --debug --dart-define=API_BASE_URL=http://10.0.2.2:5000/api/v1`). Not tried on a real phone. The file picker was not tried on Android.
  - Debug builds allow plain http for the local backend; release builds do not, so the deployed server must use https.
  - The Android `applicationId` is still `com.example.flutter_application_1`. Change it before registering the app with Firebase.
- Password reset: the backend has no endpoint for it.
