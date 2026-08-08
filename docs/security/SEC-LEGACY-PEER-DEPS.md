# SEC-LEGACY-PEER-DEPS

**Status:** OPEN (debt)  
**Severity:** MEDIUM  
**Date:** 2026-08-08

## Where

| Location | Flag | Touched in P1? |
|----------|------|----------------|
| `frontend/Dockerfile` | `npm ci --legacy-peer-deps` | **No** (pre-existing local dirty file; story forbids edits) |
| `.github/workflows/security-scan.yml` | same flag | Kept intentionally to match Dockerfile until peers fixed |

## Probable cause (no install performed)

Frontend uses **React 19** (`react` / `react-dom` ^19) while several UI libraries historically declare peers for React 17/18. CI/Docker use `--legacy-peer-deps` so `npm ci` ignores peer conflicts.

Do not remove the flag until a dedicated story:

1. runs a controlled `npm ci` **without** the flag in a clean worktree;
2. records peer conflict output;
3. upgrades or replaces conflicting packages;
4. updates Dockerfile + CI together.

## Out of scope for P1

- Changing application dependency versions.
- Editing `frontend/Dockerfile`.
