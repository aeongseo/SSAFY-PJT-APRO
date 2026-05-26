#!/usr/bin/env bash
# 로컬 dev 용 self-signed TLS 인증서 생성 스크립트.
#
# 운영 EC2 는 Let's Encrypt 를 사용한다 (infra/nginx/ssl/README.md 참고).
# 본 스크립트가 만든 인증서는 절대 운영에 사용하지 말 것.
#
# 사용:
#   bash infra/nginx/ssl/generate-self-signed.sh
#
# 생성:
#   infra/nginx/ssl/fullchain.pem  — 인증서
#   infra/nginx/ssl/privkey.pem    — 개인키
# 둘 다 .gitignore 됨.

set -euo pipefail

SSL_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CERT="${SSL_DIR}/fullchain.pem"
KEY="${SSL_DIR}/privkey.pem"

if [[ -f "${CERT}" && -f "${KEY}" ]]; then
    echo "Cert already exists at ${SSL_DIR}. Remove first to regenerate."
    exit 0
fi

# CN/SAN 은 localhost 와 dev 도메인 둘 다 커버.
# -subj 인자만 Git Bash (MSYS/MinGW) 가 Windows 경로로 변환하는 것을 막기 위해
# 더블슬래시 (`//`) prefix 를 사용한다. Linux/macOS bash 에서는 // 가 / 와 동일.
openssl req -x509 -nodes -newkey rsa:2048 -days 365 \
    -keyout "${KEY}" \
    -out "${CERT}" \
    -subj "//C=KR/ST=Seoul/L=Seoul/O=apro-dev/CN=localhost" \
    -addext "subjectAltName=DNS:localhost,DNS:k14a109.p.ssafy.io,IP:127.0.0.1"

chmod 600 "${KEY}"
echo "Self-signed cert generated:"
echo "  ${CERT}"
echo "  ${KEY}"
echo
echo "브라우저 첫 접속 시 경고가 뜨면 '고급 -> 진행' 을 눌러 통과한다."
