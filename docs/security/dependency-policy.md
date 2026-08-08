# Dependency and supply-chain policy (DataChef)

Short operational policy. Full audit: `_bmad-output/implementation-artifacts/datachef-security-supply-chain-audit.md`.

## JavaScript (frontend)

- **Official package manager:** npm.
- **Lockfile:** `frontend/package-lock.json` only (no `pnpm-lock.yaml` / `yarn.lock`).
- **CI install:** `npm ci` (currently with `--legacy-peer-deps` — see debt `SEC-LEGACY-PEER-DEPS`).
- Agents must not auto-install or auto-update dependencies.
- Review `package.json` + lockfile on every dependency change.
- Do not run `npm audit fix` without a dedicated story and review.
- Future gate: fail CI on new high/critical advisories after triage (not fail-closed on legacy noise yet).

## Python (backend)

- Today: unpinned ranges in `requirements.txt` / `pyproject.toml`.
- Debt: `SEC-PYTHON-REPRODUCIBLE-DEPS` (pip-tools / uv lock / constraints — not implemented in P1).
- CI runs `pip-audit` informationally.

## GitHub Actions

- Pin third-party and GitHub actions to **full commit SHA** (human tag in comment).
- Least-privilege `permissions:` per workflow.
- Images: publish `:latest` **and** `:${{ github.sha }}`. Deploy may still consume `:latest` until a dedicated deploy story switches the stack.

## Secrets

- Never version `.env`, `.env.prod`, keys, dumps, or credentials.
- Never print secrets in logs or chat.
- Rotate only after a confirmed incident (separate playbook).
- CI: gitleaks on push/PR (`security-scan.yml`). Private GitHub repos may need `GITLEAKS_LICENSE`.

## AI coding agents

- Follow `.cursor/rules/supply-chain-security.mdc`.
- BMAD skills live under `.agents/` and are **not** a substitute for Cursor security rules.

## P2 (not in this story)

- SBOM for images; image vulnerability scanning; provenance/attestations.
- `dependency-review-action` when PR-based flow is standard.
- Deploy by immutable digest/SHA tag instead of `:latest`.
