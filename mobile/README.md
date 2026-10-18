# Mobile app (Flutter)

Copied from your UI prototype (`gaitsafe_ai`, 13 screens). In Milestone 1 the code is unchanged; screens still show built-in sample values, not real results.

Milestone 6 will:

- add an API client, repositories and secure token storage (`flutter_secure_storage`);
- replace every hard-coded value with data from `/api/v1`;
- show each metric's label (measured / estimated / unavailable) and the data origin (device / simulated);
- replace the broken default widget test.

The API base URL will come from `--dart-define=API_BASE_URL=...`, not from source code.
