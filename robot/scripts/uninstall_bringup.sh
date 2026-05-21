#!/usr/bin/env bash
# APRO robot 부팅 자동화 제거 스크립트 (S14P31A109-306).

set -euo pipefail

if [[ $EUID -ne 0 ]]; then
  echo "ERROR: must run as root (use sudo)" >&2
  exit 1
fi

echo "[1/3] Stopping + disabling units"
systemctl disable --now apro-robot.service     || true
systemctl disable --now apro-can-setup.service || true

echo "[2/3] Removing unit files"
rm -f /etc/systemd/system/apro-robot.service
rm -f /etc/systemd/system/apro-can-setup.service
rm -f /etc/apro_role

echo "[3/3] systemctl daemon-reload"
systemctl daemon-reload

echo "Uninstall complete."
