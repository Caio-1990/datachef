"""Guard: frontend must use a single npm lockfile (P1 supply-chain)."""

from __future__ import annotations

from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
FRONTEND = ROOT / "frontend"


@pytest.mark.skipif(not FRONTEND.is_dir(), reason="frontend/ ausente")
def test_frontend_single_npm_lockfile() -> None:
    assert (FRONTEND / "package-lock.json").is_file()
    assert not (FRONTEND / "pnpm-lock.yaml").exists()
    assert not (FRONTEND / "yarn.lock").exists()
