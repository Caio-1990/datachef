# SEC-PYTHON-REPRODUCIBLE-DEPS

**Status:** DEFERRED (P2)  
**Severity:** MEDIUM  
**Date:** 2026-08-08

## Current state

- `backend/requirements.txt` and `backend/pyproject.toml` list direct deps **without** exact pins.
- No `requirements.lock` / `uv.lock` / Poetry lock in repo.
- Runtime image installs via `pip install -r requirements.txt` (`backend/Dockerfile`).

## Risk

Non-reproducible builds; silent minor/major upgrades at image build time; harder incident response for Python supply-chain events.

## Recommended future strategies (pick one in a dedicated story)

1. **pip-tools:** pin `requirements.in` → compile `requirements.txt` with hashes.  
2. **uv:** `uv lock` + sync in Docker/CI.  
3. **constraints file:** keep flexible directs + strict constraints.

Do **not** mass-upgrade packages in the same story as introducing the lock.
