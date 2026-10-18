# Database migrations

Alembic migrations managed by Flask-Migrate. They are generated in Milestone 5, when the database models (users, elderly profiles, devices, monitoring sessions, gait analyses, assessments, notifications) are added:

```
cd backend
flask --app wsgi db init -d ../migrations     # once
flask --app wsgi db migrate -d ../migrations -m "describe change"
flask --app wsgi db upgrade -d ../migrations
```
