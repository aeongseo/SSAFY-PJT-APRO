#!/bin/bash
# APRO robot 워크스페이스 외부 패키지 setup.
#
# - Slamtec RPLiDAR C1 드라이버 (sllidar_ros2)는 외부 코드라 본 repo에 commit하지 않고
#   본 스크립트로 robot/src/external/ 아래에 clone.
# - 추후 외부 패키지 추가 시 본 스크립트에 git clone 라인을 더한다.
#
# Usage:
#   bash robot/scripts/setup_external_pkgs.sh
#
# 이후 빌드:
#   cd robot && colcon build --symlink-install

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WS_DIR="$(dirname "$SCRIPT_DIR")"
SRC_DIR="$WS_DIR/src"
EXTERNAL_DIR="$SRC_DIR/external"

mkdir -p "$EXTERNAL_DIR"
cd "$EXTERNAL_DIR"

# ---- sllidar_ros2 (Slamtec 공식 RPLiDAR C1 드라이버) ----
if [ ! -d sllidar_ros2 ]; then
    echo "Cloning sllidar_ros2..."
    git clone https://github.com/Slamtec/sllidar_ros2.git
else
    echo "sllidar_ros2 already present, skipping clone."
fi

echo ""
echo "External packages ready in: $EXTERNAL_DIR"
echo ""
echo "Next: cd $WS_DIR && colcon build --symlink-install"
