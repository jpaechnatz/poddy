"""Runs scripts/check_migrations.py, which upgrades throwaway SQLite databases.

Poddy upgrades its database on every container start, so a migration that only
fails on a database with data (e.g. a NOT NULL column without a default) would
put production into a restart loop. The script checks a fresh database against
the models and upgrades a seeded database from each parent of the head
revision. It runs in a subprocess because alembic's env.py reconfigures
logging, which would leak into the other tests.
"""

import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "check_migrations.py"


def test_migrations_upgrade_with_data_and_match_models() -> None:
    result = subprocess.run(
        [sys.executable, str(SCRIPT)],
        capture_output=True,
        text=True,
        timeout=300,
        check=False,
    )
    output = result.stdout + result.stderr
    assert result.returncode == 0, output[-4000:]
    assert "OK: all migration checks passed" in result.stdout
