# GaitSafe AI family app (Flutter)

The family side of GaitSafe AI, named and styled after the owner's FYP1 prototype. It shows a relative's analysed walks, trends, personal baseline (M8), alerts and cameras, all from `/api/v1` (`docs/api.md`). It holds no sample data. Design decisions, and what changed from the prototype and why, are in [DESIGN.md](DESIGN.md).

> Abnormal-gait awareness only. It does not diagnose, predict or rule out a stroke.

## Screens

| Tab | Shows |
| --- | --- |
| Home | Today's result, the last seven days, today's walks and measures, camera status, a possible fall with its picture |
| Analysis | The trend of one measure (week / month / year) against the person's usual range; the last 30 days |
| Notifications | Possible falls, walking changes, the daily walking check, camera off / back on |
| Profile | The account, the person looked after, cameras (binding by Bluetooth), family members, settings, language (English / Chinese) |

Measures are shown as measured or as "about" (estimated from one camera). Front-view values are a guide until they are checked against a reference.

## Run

The server address is set at build time, never in the code:

```
flutter run --dart-define=API_BASE_URL=http://<server>:5000/api/v1
```

Without it the app shows a message instead of guessing an address.

On Windows the Flutter SDK is in a folder whose name has a space (`fyp prototype`). `flutter test` and `flutter build` then fail in a native-assets hook. Call the SDK by its short path instead (`C:\Users\<you>\Desktop\FYPPRO~1\flutter\bin\flutter.bat`).

### Sample-data app (user testing)

```
flutter build apk --release -t lib/main_demo.dart
```

Built from `lib/main_demo.dart` it is a separate app: package `com.gaitsafe.app.sample`, named "GaitSafe Sample", so it installs next to the live app (`com.gaitsafe.app`) instead of replacing it. `android/app/build.gradle.kts` picks this from the build target. It shows only sample data, needs no server or account, and gets no Firebase settings (no push).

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
- `safety_words_test.dart`: the medical-safety wording rules on every English text (Chinese: `language_test.dart`).
- The other files test one screen or one app issue each (`docs/app-issues.md`).

## Good to know

- **Phones**: used on one Android 12 phone. The iOS, web and desktop folders are Flutter's templates and were not tried; the connected app does not run on the web.
- **Push notifications** use Firebase Cloud Messaging and need `android/app/google-services.json` (git-ignored). Without it the app runs, and alerts appear in the Notifications tab only.
- **Forgot password** sends a 6-digit code by email from the server.
- Debug builds allow plain http for a local backend; release builds do not, so a deployed server must use https.
