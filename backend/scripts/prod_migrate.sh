#!/usr/bin/env sh
# Executa migracoes Alembic no container backend em producao (Docker Swarm).
set -eu

BACKEND_CID="$(docker ps -q -f name=datachef_backend | head -n1)"
if [ -z "$BACKEND_CID" ]; then
  BACKEND_CID="$(docker ps -q -f name=datachef.*backend | head -n1)"
fi

if [ -z "$BACKEND_CID" ]; then
  echo "Container backend nao encontrado. Liste com: docker ps"
  exit 1
fi

echo "Migrando via container ${BACKEND_CID}..."
docker exec "$BACKEND_CID" alembic upgrade head
echo "Migracao concluida."
