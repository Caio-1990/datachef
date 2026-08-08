#!/bin/sh
# Garante IFOOD_PORTAL_UPLOAD_ROOT gravável com named volume (ownership root no 1º mount).
# Drop de privilégios para appuser (uid 1000) antes de uvicorn.
set -eu

UPLOAD_ROOT="${IFOOD_PORTAL_UPLOAD_ROOT:-/app/var/ifood_portal_uploads}"

mkdir -p "$UPLOAD_ROOT"

if [ "$(id -u)" = "0" ]; then
  chown -R appuser:appuser "$UPLOAD_ROOT"
  exec runuser -u appuser -- "$@"
fi

exec "$@"
