#!/usr/bin/env bash
# APRO robot 부팅 자동화 설치 스크립트 (S14P31A109-306).
#
# 동작:
#   1. /etc/apro_role 에 leader / follower 기록
#   2. systemd unit 2개 복사 + enable
#   3. seonil 유저를 dialout 그룹 가입 (RPLiDAR /dev/ttyUSB0 권한)
#
# 사용:
#   sudo ./install_bringup.sh leader    # pi.local (robot1)
#   sudo ./install_bringup.sh follower  # pi2.local (robot2)

set -euo pipefail

if [[ $EUID -ne 0 ]]; then
  echo "ERROR: must run as root (use sudo)" >&2
  exit 1
fi

ROLE="${1:-}"
if [[ "$ROLE" != "leader" && "$ROLE" != "follower" ]]; then
  echo "Usage: sudo $0 {leader|follower}" >&2
  exit 1
fi

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
SYSTEMD_SRC="$SCRIPT_DIR/systemd"

echo "[1/4] Writing /etc/apro_role = $ROLE"
echo "$ROLE" > /etc/apro_role
chmod 644 /etc/apro_role

echo "[2/4] Installing systemd units"
install -m 644 "$SYSTEMD_SRC/apro-can-setup.service" /etc/systemd/system/
install -m 644 "$SYSTEMD_SRC/apro-robot.service"     /etc/systemd/system/

echo "[3/4] Ensuring seonil in dialout group (RPLiDAR access)"
if id -nG seonil | grep -qw dialout; then
  echo "  already member"
else
  usermod -aG dialout seonil
  echo "  added — re-login required for the change to take effect"
fi

echo "[4/4] Reloading systemd + enabling units"
systemctl daemon-reload
systemctl enable apro-can-setup.service
systemctl enable apro-robot.service

cat <<EOF

Install complete.
Next steps:
  - colcon build the workspace as user seonil:
      cd /home/seonil/S14P31A109/robot && colcon build --symlink-install
  - Start now (without reboot):
      sudo systemctl start apro-can-setup.service
      sudo systemctl start apro-robot.service
  - Or just reboot. Check status:
      systemctl status apro-can-setup.service apro-robot.service
      journalctl -u apro-robot.service -f
EOF
