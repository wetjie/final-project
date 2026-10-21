"""Data survives a restart (a new app instance on the same database file),
and the Alembic migration creates exactly the tables the models define."""
import os
import subprocess
import sys
from pathlib import Path

import sqlalchemy as sa

from app import create_app
from app.extensions import db
from conftest import auth, register

BACKEND = Path(__file__).resolve().parents[1]


def make_app(db_file, uploads):
    return create_app({"APP_ENV": "test", "SQLALCHEMY_DATABASE_URI": f"sqlite:///{db_file.as_posix()}",
                       "UPLOAD_DIR": str(uploads), "ANALYSIS_MODE": "sync", "SECRET_KEY": "x" * 48})


def test_data_persists_across_restart(tmp_path, monkeypatch):
    for name in ("SECRET_KEY", "DATABASE_URL"):
        monkeypatch.delenv(name, raising=False)
    db_file = tmp_path / "papa_go.db"
    first = make_app(db_file, tmp_path / "u")
    with first.app_context():
        db.create_all()
    c1 = first.test_client()
    h = auth(register(c1))
    c1.post("/api/v1/elderly", json={"full_name": "Grandpa"}, headers=h)
    with first.app_context():
        db.engine.dispose()

    second = make_app(db_file, tmp_path / "u")          # "restart"
    c2 = second.test_client()
    login = c2.post("/api/v1/auth/login", json={"email": "a@example.com", "password": "correct-horse"})
    assert login.status_code == 200
    names = [e["full_name"] for e in c2.get("/api/v1/elderly", headers=auth(login.get_json()["data"])).get_json()["data"]]
    assert names == ["Grandpa"]
    with second.app_context():
        db.engine.dispose()


def test_migration_matches_models(tmp_path, monkeypatch):
    db_file = tmp_path / "migrated.db"
    env = {**os.environ, "APP_ENV": "development", "DATABASE_URL": f"sqlite:///{db_file.as_posix()}",
           "SECRET_KEY": "x" * 48, "ANALYSIS_MODE": "sync"}
    r = subprocess.run([sys.executable, "-m", "flask", "--app", "wsgi", "db", "upgrade"], cwd=BACKEND, env=env,
                       capture_output=True, text=True, timeout=120)
    assert r.returncode == 0, r.stderr[-2000:]
    engine = sa.create_engine(f"sqlite:///{db_file.as_posix()}")
    insp = sa.inspect(engine)
    migrated = set(insp.get_table_names()) - {"alembic_version"}
    columns = {t: {c["name"] for c in insp.get_columns(t)} for t in migrated}
    engine.dispose()
    assert migrated == set(db.metadata.tables)
    for name, table in db.metadata.tables.items():
        assert columns[name] == {c.name for c in table.columns}, f"columns of {name} differ from the migration"
