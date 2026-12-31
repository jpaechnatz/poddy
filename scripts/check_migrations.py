"""Check the alembic migrations against throwaway SQLite databases.

Poddy runs `flask db upgrade` on every start, so a broken migration means the
container never comes up. This script checks what the single-head test
(src/tests/test_migrations.py) cannot:

1. A fresh database upgrades to head, and the result matches the models
   (alembic `check`: no pending autogenerate operations).
2. For each parent of the head revision (after an upstream merge these are the
   fork's previous head and upstream's new revision), a database at that
   revision with one row in every table upgrades to head without losing rows.
   This catches e.g. a new NOT NULL column without a default, which a fresh
   database never notices but a production database with data does.

Run it after every model change or upstream merge:

    uv run python scripts/check_migrations.py

src/tests/test_migrations_upgrade.py runs it as part of ./scripts/ci.sh.
Exit code 0 means every check passed.
"""

from __future__ import annotations

import os
import sqlite3
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path

from alembic.config import Config
from alembic.script import ScriptDirectory
from flask import Flask
from flask_migrate import Migrate, check, upgrade

REPO_ROOT = Path(__file__).resolve().parents[1]
MIGRATIONS_DIR = REPO_ROOT / "src" / "migrations"


def _seed_every_table(db_path: Path) -> dict[str, int]:
    """Insert one row into every table, filling only the required columns.

    Values are dummies of the column's type; SQLite does not enforce foreign
    keys here, so no parent rows are needed. Returns the row count per table.
    """
    conn = sqlite3.connect(db_path)
    try:
        tables = [
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' "
                "AND name NOT LIKE 'sqlite_%' AND name != 'alembic_version'"
            )
        ]
        for table in tables:
            columns = []
            values: list[object] = []
            for _cid, name, col_type, notnull, default, pk in conn.execute(
                f'PRAGMA table_info("{table}")'
            ):
                # Only an INTEGER primary key gets its value from SQLite.
                auto_pk = pk and "INT" in str(col_type).upper()
                if auto_pk or (not notnull and not pk) or default is not None:
                    continue
                columns.append(f'"{name}"')
                values.append(_dummy_value(str(col_type), table, name))
            if columns:
                placeholders = ", ".join("?" for _ in columns)
                conn.execute(
                    f'INSERT INTO "{table}" ({", ".join(columns)}) '
                    f"VALUES ({placeholders})",
                    values,
                )
            else:
                conn.execute(f'INSERT INTO "{table}" DEFAULT VALUES')
        conn.commit()
        return {
            table: conn.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
            for table in tables
        }
    finally:
        conn.close()


def _dummy_value(col_type: str, table: str, column: str) -> object:
    upper = col_type.upper()
    if "INT" in upper or "BOOL" in upper:
        return 0
    if any(kind in upper for kind in ("REAL", "FLOAT", "DOUBLE", "NUMERIC")):
        return 0.0
    if "DATE" in upper or "TIME" in upper:
        return datetime.now(UTC).strftime("%Y-%m-%d %H:%M:%S")
    # Unique text columns (guid, username, ...) get a value unique per table.
    return f"seed-{table}-{column}"


def _row_counts(db_path: Path) -> dict[str, int]:
    conn = sqlite3.connect(db_path)
    try:
        tables = [
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' "
                "AND name NOT LIKE 'sqlite_%' AND name != 'alembic_version'"
            )
        ]
        return {
            table: conn.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0]
            for table in tables
        }
    finally:
        conn.close()


def _versions(db_path: Path) -> set[str]:
    conn = sqlite3.connect(db_path)
    try:
        return {
            row[0] for row in conn.execute("SELECT version_num FROM alembic_version")
        }
    finally:
        conn.close()


def main() -> int:
    workdir = Path(tempfile.mkdtemp(prefix="poddy-migrations-"))
    # Keep the app from touching the Docker paths (/app/src/instance).
    os.environ["PODLY_INSTANCE_DIR"] = str(workdir / "instance")
    sys.path.insert(0, str(REPO_ROOT / "src"))

    # The app package is imported only now, after PODLY_INSTANCE_DIR is set.
    import app.models  # noqa: F401  (registers the models for `check`)
    from app.extensions import db

    alembic_config = Config()
    alembic_config.set_main_option("script_location", str(MIGRATIONS_DIR))
    script = ScriptDirectory.from_config(alembic_config)
    heads = script.get_heads()
    if len(heads) != 1:
        print(f"FAIL: expected one alembic head, found {heads}")
        return 1
    head = heads[0]
    head_revision = script.get_revision(head)
    parents = head_revision.down_revision if head_revision else None
    parent_revisions = (
        []
        if parents is None
        else [parents]
        if isinstance(parents, str)
        else list(parents)
    )

    def make_app(db_path: Path) -> Flask:
        flask_app = Flask(f"migrations-{db_path.stem}")
        flask_app.config["SQLALCHEMY_DATABASE_URI"] = f"sqlite:///{db_path}"
        db.init_app(flask_app)
        Migrate(flask_app, db, directory=str(MIGRATIONS_DIR))
        return flask_app

    failures: list[str] = []

    fresh = workdir / "fresh.db"
    with make_app(fresh).app_context():
        upgrade()
        try:
            check()
        except (Exception, SystemExit) as exc:  # noqa: BLE001
            failures.append(
                f"fresh database does not match the models: {_describe(exc)}"
            )
    if _versions(fresh) != {head}:
        failures.append(f"fresh database ended at {_versions(fresh)}, not {head}")
    print(f"fresh database -> {head}: checked")

    for parent in parent_revisions:
        db_path = workdir / f"from-{parent}.db"
        flask_app = make_app(db_path)
        with flask_app.app_context():
            upgrade(revision=parent)
        before = _seed_every_table(db_path)
        with flask_app.app_context():
            try:
                upgrade()
            except (Exception, SystemExit) as exc:  # noqa: BLE001
                failures.append(
                    f"upgrade {parent} -> {head} with data failed: {_describe(exc)}"
                )
                continue
            try:
                check()
            except (Exception, SystemExit) as exc:  # noqa: BLE001
                failures.append(
                    f"{parent} -> {head} does not match the models: {_describe(exc)}"
                )
        after = _row_counts(db_path)
        lost = {
            t: (n, after.get(t, 0)) for t, n in before.items() if after.get(t, 0) < n
        }
        if lost:
            failures.append(f"upgrade {parent} -> {head} lost rows: {lost}")
        if _versions(db_path) != {head}:
            failures.append(f"{parent} ended at {_versions(db_path)}, not {head}")
        print(f"{parent} with data -> {head}: checked")

    for failure in failures:
        print(f"FAIL: {failure}")
    if not failures:
        print("OK: all migration checks passed")
    return 1 if failures else 0


def _describe(exc: BaseException) -> str:
    # Flask-Migrate's `check` logs the differences and exits with code 1.
    if isinstance(exc, SystemExit):
        return "see the alembic error above"
    return str(exc)


if __name__ == "__main__":
    sys.exit(main())
