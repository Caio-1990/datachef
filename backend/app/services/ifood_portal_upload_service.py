"""Upload seguro de XLSX — Story 3.2 (sem parser de layout/linhas)."""

from __future__ import annotations

import hashlib
import re
import shutil
import zipfile
from pathlib import Path, PurePosixPath

from fastapi import HTTPException, UploadFile, status
from openpyxl.utils.exceptions import InvalidFileException

from app.core.settings import Settings, get_settings
from app.integrations.ifood_portal.workbook_loader import load_ifood_portal_workbook
from app.models.ifood_portal_enums import (
    IfoodPortalImportStatus,
    IfoodPortalImportType,
    IfoodPortalStorageStatus,
)
from app.models.user import User
from app.services.audit_service import AuditService
from app.services.ifood_portal_import_service import IfoodPortalImportService
from app.services.ifood_portal_path_security import (
    UnsafeStoragePathError,
    resolve_upload_root,
    safe_resolve_under_root,
)

_CHUNK_SIZE = 1024 * 1024
_FILENAME_MAX = 200
_CONTROL_RE = re.compile(r"[\x00-\x1f\x7f]")


def sanitize_original_filename(filename: str | None) -> str:
    raw = (filename or "upload.xlsx").replace("\\", "/")
    name = PurePosixPath(raw).name.strip() or "upload.xlsx"
    name = _CONTROL_RE.sub("", name)
    if len(name) > _FILENAME_MAX:
        stem = Path(name).stem[: _FILENAME_MAX - 5]
        name = f"{stem}.xlsx"
    return name or "upload.xlsx"


def build_storage_key(*, tenant_id: str, import_id: str) -> str:
    return f"{tenant_id}/{import_id}/source.xlsx"


def resolve_storage_path(settings: Settings, storage_key: str) -> Path:
    try:
        return safe_resolve_under_root(
            resolve_upload_root(settings.ifood_portal_upload_root),
            storage_key,
        )
    except UnsafeStoragePathError as exc:
        raise ValueError(str(exc)) from exc


def validate_xlsx_structure(path: Path) -> None:
    """Valida container XLSX (ZIP + openpyxl). Não lê conteúdo de negócio."""
    if path.stat().st_size == 0:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Arquivo vazio.")

    try:
        if not zipfile.is_zipfile(path):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Arquivo nao e um XLSX valido.",
            )
        with zipfile.ZipFile(path, "r") as zf:
            names = set(zf.namelist())
            if "[Content_Types].xml" not in names or not any(n.startswith("xl/") for n in names):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Arquivo nao possui estrutura XLSX.",
                )
    except HTTPException:
        raise
    except zipfile.BadZipFile as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Arquivo ZIP/XLSX invalido.",
        ) from exc

    try:
        wb = load_ifood_portal_workbook(path, data_only=True)
    except InvalidFileException as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Nao foi possivel abrir o workbook XLSX.",
        ) from exc
    except Exception as exc:  # noqa: BLE001
        msg = str(exc).lower()
        if "password" in msg or "encrypt" in msg:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Arquivo protegido por senha nao e suportado.",
            ) from exc
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Workbook XLSX invalido.",
        ) from exc

    try:
        if not wb.sheetnames:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Workbook sem abas.",
            )
    finally:
        wb.close()


def cleanup_import_dir(settings: Settings, *, tenant_id: str, import_id: str) -> None:
    try:
        root = resolve_upload_root(settings.ifood_portal_upload_root)
        folder = safe_resolve_under_root(root, f"{tenant_id}/{import_id}")
    except UnsafeStoragePathError:
        return
    if folder.exists() and folder.is_dir():
        shutil.rmtree(folder, ignore_errors=True)


class IfoodPortalUploadService:
    def __init__(
        self,
        import_service: IfoodPortalImportService,
        *,
        settings: Settings | None = None,
    ) -> None:
        self.import_service = import_service
        self.session = import_service.session
        self.repository = import_service.repository
        self.settings = settings or get_settings()

    async def _fail_pending(
        self,
        row_id: str,
        tenant_id: str,
        *,
        error_code: str,
        error_message: str,
    ) -> None:
        row = await self.repository.get_by_id_and_tenant(row_id, tenant_id)
        if row is None:
            return
        if row.status != IfoodPortalImportStatus.PENDING.value:
            return
        await self.import_service.transition_status(
            row,
            IfoodPortalImportStatus.FAILED,
            error_code=error_code,
            error_message=error_message[:500],
        )
        await self.session.commit()

    async def upload(
        self,
        actor: User,
        *,
        import_type: str,
        file: UploadFile | None,
    ) -> dict:
        try:
            type_value = IfoodPortalImportType(import_type).value
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="import_type invalido.",
            ) from exc

        if file is None or not (file.filename or "").strip():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Arquivo ausente.",
            )

        original_filename = sanitize_original_filename(file.filename)
        if not original_filename.lower().endswith(".xlsx"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Extensao invalida. Envie um arquivo .xlsx.",
            )

        content_length = file.size
        if content_length is None and file.headers.get("content-length"):
            try:
                content_length = int(file.headers["content-length"])
            except ValueError:
                content_length = None
        if content_length is not None and content_length > self.settings.ifood_portal_max_upload_bytes:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail="Arquivo excede o limite permitido.",
            )
        if content_length == 0:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Arquivo vazio.")

        row = await self.import_service.create_pending_import(
            tenant_id=actor.tenant_id,
            import_type=type_value,
            uploaded_by_user_id=actor.id,
        )
        await self.session.flush()
        import_id = row.id

        storage_key = build_storage_key(tenant_id=actor.tenant_id, import_id=import_id)
        path = resolve_storage_path(self.settings, storage_key)
        path.parent.mkdir(parents=True, exist_ok=True)

        hasher = hashlib.sha256()
        size = 0
        try:
            with path.open("wb") as out:
                while True:
                    chunk = await file.read(_CHUNK_SIZE)
                    if not chunk:
                        break
                    size += len(chunk)
                    if size > self.settings.ifood_portal_max_upload_bytes:
                        raise HTTPException(
                            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                            detail="Arquivo excede o limite permitido.",
                        )
                    hasher.update(chunk)
                    out.write(chunk)

            if size == 0:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Arquivo vazio.",
                )

            validate_xlsx_structure(path)
            file_sha256 = hasher.hexdigest()

            conflict = await self.repository.find_hash_conflict(
                tenant_id=actor.tenant_id,
                import_type=type_value,
                file_sha256=file_sha256,
                exclude_id=import_id,
            )
            if conflict is not None:
                cleanup_import_dir(
                    self.settings, tenant_id=actor.tenant_id, import_id=import_id
                )
                row.original_filename = original_filename
                row.file_sha256 = file_sha256
                row.file_size_bytes = size
                await self.import_service.transition_status(
                    row,
                    IfoodPortalImportStatus.FAILED,
                    error_code="DUPLICATE_FILE",
                    error_message="Arquivo duplicado neste tenant e tipo.",
                )
                await self.import_service.register_error(
                    tenant_id=actor.tenant_id,
                    import_id=import_id,
                    error_code="DUPLICATE_FILE",
                    message="Arquivo ja enviado anteriormente.",
                )
                audit = AuditService(self.session)
                await audit.log_event(
                    tenant_id=actor.tenant_id,
                    user_id=actor.id,
                    action="ifood_portal.import.upload",
                    resource="ifood_portal_import",
                    resource_id=import_id,
                    ip_address=None,
                    user_agent=None,
                    result="conflict",
                    detail={
                        "import_type": type_value,
                        "original_filename": original_filename,
                        "file_size_bytes": size,
                        "file_sha256": file_sha256,
                        "previous_import_id": conflict.id,
                    },
                )
                await self.session.commit()
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail={
                        "message": "Este arquivo ja foi enviado para este tipo de importacao.",
                        "previous_import_id": conflict.id,
                        "previous_status": conflict.status,
                        "previous_created_at": (
                            conflict.created_at.isoformat() if conflict.created_at else None
                        ),
                    },
                )

            row.original_filename = original_filename
            row.storage_key = storage_key
            row.file_sha256 = file_sha256
            row.file_size_bytes = size
            row.storage_status = IfoodPortalStorageStatus.AVAILABLE.value
            await self.repository.save(row)
            row = await self.import_service.transition_status(
                row, IfoodPortalImportStatus.UPLOADED
            )

            audit = AuditService(self.session)
            await audit.log_event(
                tenant_id=actor.tenant_id,
                user_id=actor.id,
                action="ifood_portal.import.upload",
                resource="ifood_portal_import",
                resource_id=row.id,
                ip_address=None,
                user_agent=None,
                result="success",
                detail={
                    "import_type": type_value,
                    "original_filename": original_filename,
                    "file_size_bytes": size,
                    "file_sha256": file_sha256,
                },
            )
            await self.session.commit()
            return {
                "id": row.id,
                "import_type": row.import_type,
                "status": row.status,
                "original_filename": row.original_filename,
                "file_size_bytes": row.file_size_bytes,
                "file_sha256": row.file_sha256,
                "created_at": row.created_at,
            }
        except HTTPException as exc:
            if exc.status_code == status.HTTP_409_CONFLICT:
                raise
            cleanup_import_dir(self.settings, tenant_id=actor.tenant_id, import_id=import_id)
            detail = exc.detail if isinstance(exc.detail, str) else "Falha no upload."
            try:
                await self._fail_pending(
                    import_id,
                    actor.tenant_id,
                    error_code="UPLOAD_FAILED",
                    error_message=detail,
                )
            except Exception:  # noqa: BLE001
                await self.session.rollback()
            raise
        except Exception:
            cleanup_import_dir(self.settings, tenant_id=actor.tenant_id, import_id=import_id)
            try:
                await self._fail_pending(
                    import_id,
                    actor.tenant_id,
                    error_code="UPLOAD_FAILED",
                    error_message="Falha interna no upload.",
                )
            except Exception:  # noqa: BLE001
                await self.session.rollback()
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Falha ao processar o arquivo.",
            ) from None
        finally:
            await file.close()
