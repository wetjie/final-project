# Database migrations

Alembic migrations managed by Flask-Migrate. The migration folder is configured in `create_app()`, so no `-d` flag is needed.

| Revision | Content |
| --- | --- |
| `d1f6b3a8c902` | `push_tokens`: phones that receive a family member's push notifications (Firebase Cloud Messaging) |
| `2feae9f935e6` | `elderly_users.height_cm`, `devices.camera_vfov_deg`, `monitoring_sessions.camera_vfov_deg` (distance estimates) |
| `8b7f6874af26` | Milestone 7: `devices.firmware_version`, `devices.last_heartbeat`, `gait_videos.frame_count` |
| `4004da119483` | Initial schema (Milestone 5): accounts, refresh_tokens, family_members, settings, elderly_users, family_elderly, devices, monitoring_sessions, gait_videos, gait_analyses, gait_metrics, assessments, notifications |

```
cd backend
flask --app wsgi db upgrade                       # create / update the database
flask --app wsgi db migrate -m "describe change"  # after changing app/models.py
```

On Windows, if `db migrate` fails with `Template uri "../migrations/script.py.mako" is invalid`, pass the folder as an absolute path: `-d C:/…/papa_go_v2/migrations`.

`tests/test_persistence.py::test_migration_matches_models` runs `db upgrade` on an empty database and checks that it creates exactly the tables and columns the models define.
