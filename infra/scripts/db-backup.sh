#!/usr/bin/env bash
# postgres 데이터 야간 백업 (INFRA-277).
#
# 호출: systemd timer (apro-db-backup.timer) 가 매일 03:00 KST 에 1회 실행한다.
# 산출: /var/backups/apro/apro_YYYYMMDD-HHMMSS.sql.gz
# 보존: 7일 이상 오래된 백업은 자동 삭제.
#
# 수동 실행 (검증):
#   sudo bash /var/lib/jenkins/workspace/apro-deploy/infra/scripts/db-backup.sh

set -euo pipefail

BACKUP_DIR="${BACKUP_DIR:-/var/backups/apro}"
RETENTION_DAYS="${RETENTION_DAYS:-7}"
CONTAINER="${POSTGRES_CONTAINER:-apro-postgres}"
DB_USER="${POSTGRES_USER:-apro}"
DB_NAME="${POSTGRES_DB:-apro}"

mkdir -p "${BACKUP_DIR}"

timestamp="$(date -u +%Y%m%d-%H%M%S)"
out_file="${BACKUP_DIR}/${DB_NAME}_${timestamp}.sql.gz"

echo "[$(date -Iseconds)] Starting backup → ${out_file}"

# 컨테이너 안의 pg_dump 사용 — 호스트에 postgres 클라이언트 설치 불필요.
# -Fp : plain SQL 포맷 (gzip 으로 압축). -Fc 도 가능하지만 가독성 + 복구 단순성 우선.
docker exec "${CONTAINER}" pg_dump \
    -U "${DB_USER}" \
    -d "${DB_NAME}" \
    --no-owner --no-privileges \
    | gzip -9 > "${out_file}"

bytes=$(stat -c '%s' "${out_file}")
echo "[$(date -Iseconds)] Backup done: ${bytes} bytes"

# 보존 정책 — 기간 초과 파일 자동 삭제.
deleted=$(find "${BACKUP_DIR}" -type f -name "${DB_NAME}_*.sql.gz" -mtime "+${RETENTION_DAYS}" -print -delete | wc -l)
if [[ "${deleted}" -gt 0 ]]; then
    echo "[$(date -Iseconds)] Pruned ${deleted} old backup(s) (>${RETENTION_DAYS} days)"
fi

# 마지막 백업 5개 요약 출력 — 운영 모니터링용.
echo "[$(date -Iseconds)] Recent backups:"
ls -lah "${BACKUP_DIR}" | tail -n 6
