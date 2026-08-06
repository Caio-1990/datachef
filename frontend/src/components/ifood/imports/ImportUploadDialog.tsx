import { useRef, useState } from "react";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Label } from "@/components/ui/label";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@/components/ui/select";
import { Progress } from "@/components/ui/progress";
import {
  IFOOD_PORTAL_MAX_UPLOAD_BYTES,
  type IfoodPortalImportType,
  type IfoodPortalImportUploadResponse,
} from "@/types/ifoodPortal";
import { isApiHttpError } from "@/utils/apiHttpError";
import {
  formatFileSizeBytes,
  IFOOD_PORTAL_TYPE_OPTIONS,
  isXlsxFileName,
} from "@/utils/ifoodPortalLabels";
import { Loader2 } from "lucide-react";

type ImportUploadDialogProps = {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  onUpload: (importType: IfoodPortalImportType, file: File) => Promise<IfoodPortalImportUploadResponse>;
  onSuccess: (result: IfoodPortalImportUploadResponse) => void;
};

export function ImportUploadDialog({
  open,
  onOpenChange,
  onUpload,
  onSuccess,
}: ImportUploadDialogProps) {
  const [importType, setImportType] = useState<IfoodPortalImportType | "">("");
  const [file, setFile] = useState<File | null>(null);
  const [clientError, setClientError] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [uploadProgress, setUploadProgress] = useState<number | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);

  function resetForm() {
    setImportType("");
    setFile(null);
    setClientError(null);
    setSubmitting(false);
    setUploadProgress(null);
    if (inputRef.current) inputRef.current.value = "";
  }

  function handleOpenChange(next: boolean) {
    if (submitting) return;
    if (!next) resetForm();
    onOpenChange(next);
  }

  function validate(): string | null {
    if (!importType) return "Selecione o tipo do arquivo.";
    if (!file) return "Selecione um arquivo .xlsx.";
    if (!isXlsxFileName(file.name)) return "Extensão inválida. Envie um arquivo .xlsx.";
    if (file.size <= 0) return "Arquivo vazio.";
    if (file.size > IFOOD_PORTAL_MAX_UPLOAD_BYTES) {
      return `Arquivo excede o limite de ${formatFileSizeBytes(IFOOD_PORTAL_MAX_UPLOAD_BYTES)}.`;
    }
    return null;
  }

  async function handleSubmit(event: React.FormEvent) {
    event.preventDefault();
    const validationError = validate();
    if (validationError) {
      setClientError(validationError);
      return;
    }
    if (!importType || !file) return;

    setClientError(null);
    setSubmitting(true);
    // Progresso apenas do envio HTTP — indeterminado com fetch (sem XHR).
    setUploadProgress(15);
    try {
      const tick = window.setInterval(() => {
        setUploadProgress((prev) => {
          if (prev == null || prev >= 90) return prev;
          return prev + 10;
        });
      }, 400);
      const result = await onUpload(importType, file);
      window.clearInterval(tick);
      setUploadProgress(100);
      resetForm();
      onOpenChange(false);
      onSuccess(result);
    } catch (err) {
      let message = "Falha ao enviar o arquivo.";
      if (isApiHttpError(err)) {
        if (err.status === 409) message = err.message || "Arquivo duplicado.";
        else if (err.status === 413) message = err.message || "Arquivo muito grande.";
        else if (err.status === 403) message = "Você não tem permissão para importar.";
        else if (err.status === 422 || err.status === 400) message = err.message;
        else message = err.message;
      } else if (err instanceof Error && err.message) {
        message = err.message;
      }
      setClientError(message);
      setUploadProgress(null);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <Dialog open={open} onOpenChange={handleOpenChange}>
      <DialogContent className="sm:max-w-md" aria-describedby="upload-desc">
        <DialogHeader>
          <DialogTitle>Nova importação</DialogTitle>
          <DialogDescription id="upload-desc">
            Envie uma planilha XLSX do Portal iFood. Um arquivo por envio. Tamanho máximo:{" "}
            {formatFileSizeBytes(IFOOD_PORTAL_MAX_UPLOAD_BYTES)}.
          </DialogDescription>
        </DialogHeader>

        <form className="space-y-4" onSubmit={handleSubmit} noValidate>
          <div className="space-y-2">
            <Label htmlFor="import-type">Tipo do arquivo</Label>
            <Select
              value={importType || undefined}
              onValueChange={(v) => setImportType(v as IfoodPortalImportType)}
              disabled={submitting}
            >
              <SelectTrigger id="import-type" aria-required>
                <SelectValue placeholder="Selecione o tipo" />
              </SelectTrigger>
              <SelectContent>
                {IFOOD_PORTAL_TYPE_OPTIONS.map((opt) => (
                  <SelectItem key={opt.value} value={opt.value}>
                    {opt.label}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>

          <div className="space-y-2">
            <Label htmlFor="import-file">Arquivo XLSX</Label>
            <input
              ref={inputRef}
              id="import-file"
              type="file"
              accept=".xlsx,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
              disabled={submitting}
              aria-required
              className="block w-full text-sm text-slate-600 file:mr-3 file:rounded-md file:border-0 file:bg-orange-50 file:px-3 file:py-2 file:text-sm file:font-medium file:text-orange-800 hover:file:bg-orange-100"
              onChange={(e) => {
                const next = e.target.files?.[0] ?? null;
                setFile(next);
                setClientError(null);
              }}
            />
            {file ? (
              <p className="text-xs text-slate-500">
                {file.name} · {formatFileSizeBytes(file.size)}
              </p>
            ) : null}
          </div>

          {uploadProgress != null ? (
            <div className="space-y-1" aria-live="polite">
              <Progress value={uploadProgress} className="h-2" />
              <p className="text-xs text-slate-500">Enviando arquivo…</p>
            </div>
          ) : null}

          {clientError ? (
            <p className="text-sm text-red-600" role="alert">
              {clientError}
            </p>
          ) : null}

          <DialogFooter className="gap-2 sm:gap-0">
            <Button
              type="button"
              variant="outline"
              onClick={() => handleOpenChange(false)}
              disabled={submitting}
            >
              Cancelar
            </Button>
            <Button type="submit" disabled={submitting} className="bg-orange-600 hover:bg-orange-700">
              {submitting ? (
                <>
                  <Loader2 className="mr-2 h-4 w-4 animate-spin" aria-hidden />
                  Enviando…
                </>
              ) : (
                "Enviar"
              )}
            </Button>
          </DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  );
}
