from __future__ import annotations

from tests.conftest import run_alembic


def test_models_match_migrations() -> None:
    result = run_alembic("check")
    assert result.returncode == 0, result.stdout + result.stderr


def test_downgrade_and_upgrade_round_trip() -> None:
    down = run_alembic("downgrade", "base")
    assert down.returncode == 0, down.stderr
    up = run_alembic("upgrade", "head")
    assert up.returncode == 0, up.stderr
