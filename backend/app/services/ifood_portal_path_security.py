"""Resolução segura de paths sob IFOOD_PORTAL_UPLOAD_ROOT (Story 3.7).

Nunca aceitar path absoluto do usuário, `..`, symlink externo ou apagar o root.
"""

from __future__ import annotations

from pathlib import Path


class UnsafeStoragePathError(ValueError):
    """Path rejeitado por política de segurança — mensagem sem path absoluto."""


def resolve_upload_root(root: str | Path) -> Path:
    resolved = Path(root).resolve()
    if not resolved.is_absolute():
        raise UnsafeStoragePathError("Upload root invalido.")
    return resolved


def assert_relative_storage_key(storage_key: str) -> str:
    key = (storage_key or "").strip().replace("\\", "/")
    if not key:
        raise UnsafeStoragePathError("storage_key ausente.")
    if key.startswith("/") or (len(key) > 1 and key[1] == ":"):
        raise UnsafeStoragePathError("storage_key absoluta nao permitida.")
    parts = [p for p in key.split("/") if p not in ("", ".")]
    if not parts:
        raise UnsafeStoragePathError("storage_key invalida.")
    if any(p == ".." for p in parts):
        raise UnsafeStoragePathError("Path traversal nao permitido.")
    return "/".join(parts)


def safe_resolve_under_root(root: Path, storage_key: str) -> Path:
    """Resolve arquivo relativo ao root; rejeita escape e symlink externo."""
    root_resolved = resolve_upload_root(root)
    key = assert_relative_storage_key(storage_key)
    candidate = (root_resolved / key)
    # Evitar seguir symlink na resolução intermediária quando possível.
    target = candidate.resolve(strict=False)
    try:
        target.relative_to(root_resolved)
    except ValueError as exc:
        raise UnsafeStoragePathError("Arquivo fora do upload root.") from exc

    if candidate.exists() or candidate.is_symlink():
        # Se for symlink, o alvo real também deve permanecer sob o root.
        real = candidate.resolve(strict=False)
        try:
            real.relative_to(root_resolved)
        except ValueError as exc:
            raise UnsafeStoragePathError("Symlink externo nao permitido.") from exc
        if real != target:
            try:
                target.relative_to(root_resolved)
            except ValueError as exc:
                raise UnsafeStoragePathError("Symlink externo nao permitido.") from exc
        return real
    return target


def safe_resolve_dir_under_root(root: Path, *relative_parts: str) -> Path:
    rel = "/".join(p.strip().replace("\\", "/") for p in relative_parts if p)
    return safe_resolve_under_root(root, rel)


def is_strictly_under(root: Path, path: Path) -> bool:
    """True se path é descendente estrito do root (nunca o próprio root)."""
    root_r = root.resolve()
    path_r = path.resolve(strict=False)
    if path_r == root_r:
        return False
    try:
        path_r.relative_to(root_r)
        return True
    except ValueError:
        return False
