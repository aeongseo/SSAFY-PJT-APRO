"""사전 주차 차량 spawn — 하드코딩 (BE 조회 없음).

흐름:
1. 시뮬 시작 시 builder.py 와 동일한 slot 좌표 계산
2. 지정된 apriltag IDs 에만 차량 spawn (allowlist)
3. apriltag 33 (=P3-6) 은 Ioniq 5 강제, 나머지는 랜덤
4. 모든 사전 주차 차량은 yaw=π/2 로 spawn (Y 축 정렬, 슬롯 방향)
5. spawn 결과 → /cars/registry 토픽 (JSON, latched) 발행

기본 allowlist: apriltag 1, 7, 15, 26, 27, 33 (총 6 슬롯)
Ioniq 강제: apriltag 33
"""
import json
import math
import os
import random
import subprocess

import rclpy
from rclpy.node import Node
from rclpy.qos import (
    QoSDurabilityPolicy,
    QoSHistoryPolicy,
    QoSProfile,
    QoSReliabilityPolicy,
)
from std_msgs.msg import String


# builder.py 상수 미러 (BE graph 와 일치)
PARKING_COLS = 7
SLOT_COL_GAP_M = 0.5
SLOT_CX_GAP_M = 0.7
CX_ZX_GAP_M = 0.875
P_AISLE_GAP_M = 0.875
P2_P3_GAP_M = 0.85


def _slot_x(idx_in_row: int) -> float:
    """0-indexed slot column → x 좌표 (builder.py 와 동일)."""
    C = PARKING_COLS
    return -(C - 1 - idx_in_row) * SLOT_COL_GAP_M - SLOT_CX_GAP_M - CX_ZX_GAP_M


def _row_y_map() -> dict[str, float]:
    y_p1 = P_AISLE_GAP_M
    y_p2 = -P_AISLE_GAP_M
    y_p3 = y_p2 - P2_P3_GAP_M
    y_aisle2 = y_p3 - P_AISLE_GAP_M
    y_p4 = y_aisle2 - P_AISLE_GAP_M
    return {'P1': y_p1, 'P2': y_p2, 'P3': y_p3, 'P4': y_p4}


# builder.full_node_ids(C=7) 의 apriltag 매핑 미러
# p1 = [10,11,12,13,14,15, 1]   ← P1-1..P1-7
# p2 = [22,23,24,25,26,27, 7]
# p3 = [28,29,30,31,32,33,34]
# p4 = [42,43,44,45,46,47,48]
SLOT_TO_APRILTAG: dict[str, int] = {}
_p1 = [10, 11, 12, 13, 14, 15, 1]
_p2 = [22, 23, 24, 25, 26, 27, 7]
_p3 = [28, 29, 30, 31, 32, 33, 34]
_p4 = [42, 43, 44, 45, 46, 47, 48]
for row, ids in [('P1', _p1), ('P2', _p2), ('P3', _p3), ('P4', _p4)]:
    for i, tag in enumerate(ids, start=1):
        SLOT_TO_APRILTAG[f'{row}-{i}'] = tag


class CarSpawnerNode(Node):

    def __init__(self):
        super().__init__('car_spawner')

        self.declare_parameter('world_name', 'parking')
        self.declare_parameter('sdf_dir', '')
        self.declare_parameter('ioniq_sdf', 'car.sdf')
        self.declare_parameter('tesla_sdf', 'car_model3.sdf')
        # 사전 주차 차량 spawn 대상 apriltag IDs (allowlist)
        self.declare_parameter('allowed_apriltag_ids', [1, 7, 43])
        # Ioniq 강제 apriltag IDs
        self.declare_parameter('ioniq_apriltag_ids', [7, 43])
        # Tesla 강제 apriltag IDs
        self.declare_parameter('tesla_apriltag_ids', [1])
        # 180° 회전된 차량 (통로 반대편 행 차량 — 통로 향해 보게)
        self.declare_parameter('rotated_apriltag_ids', [-1])
        # 사전 주차 차량 spawn yaw (Y 축 정렬, π/2). entry car 는 X 정렬 별도 spawn 됨.
        self.declare_parameter('parked_yaw', math.pi / 2.0)
        self.declare_parameter('z_spawn', 0.20)
        self.declare_parameter('startup_delay_sec', 10.0)

        self.world_name = self.get_parameter('world_name').value
        self.sdf_dir = self.get_parameter('sdf_dir').value
        self.ioniq_sdf = self.get_parameter('ioniq_sdf').value
        self.tesla_sdf = self.get_parameter('tesla_sdf').value
        self.allowed_ids = set(self.get_parameter('allowed_apriltag_ids').value)
        self.ioniq_ids = set(self.get_parameter('ioniq_apriltag_ids').value)
        self.tesla_ids = set(self.get_parameter('tesla_apriltag_ids').value)
        self.rotated_ids = set(self.get_parameter('rotated_apriltag_ids').value)
        self.parked_yaw = self.get_parameter('parked_yaw').value
        self.z_spawn = self.get_parameter('z_spawn').value
        startup_delay = self.get_parameter('startup_delay_sec').value

        # latched 토픽
        reg_qos = QoSProfile(
            reliability=QoSReliabilityPolicy.RELIABLE,
            durability=QoSDurabilityPolicy.TRANSIENT_LOCAL,
            history=QoSHistoryPolicy.KEEP_LAST,
            depth=1,
        )
        self.registry_pub = self.create_publisher(
            String, '/cars/registry', reg_qos,
        )
        self.spawned: list[dict] = []

        self.timer = self.create_timer(startup_delay, self._run_once)
        self.get_logger().info(
            f'car_spawner ready — startup delay {startup_delay}s, '
            f'allowed={sorted(self.allowed_ids)}, ioniq={sorted(self.ioniq_ids)}, '
            f'yaw={self.parked_yaw:.3f}'
        )

    def _run_once(self):
        self.timer.cancel()
        y_map = _row_y_map()

        for row in ('P1', 'P2', 'P3', 'P4'):
            for col in range(1, PARKING_COLS + 1):
                slot_code = f'{row}-{col}'
                tag = SLOT_TO_APRILTAG.get(slot_code)
                if tag is None or tag not in self.allowed_ids:
                    continue
                x = _slot_x(col - 1)
                y = y_map[row]
                if tag in self.tesla_ids:
                    sdf = self.tesla_sdf
                elif tag in self.ioniq_ids:
                    sdf = self.ioniq_sdf
                else:
                    sdf = self.ioniq_sdf   # default
                yaw = self.parked_yaw + math.pi if tag in self.rotated_ids else self.parked_yaw
                name = f'car_{row}_{col}'
                ok = self._spawn_car(sdf, name, x, y, yaw)
                if ok:
                    self.spawned.append({'name': name, 'x': x, 'y': y})
                    self.get_logger().info(
                        f'spawn {name} ({sdf}, tag={tag}) at ({x:.3f}, {y:.3f}) yaw={yaw:.3f}'
                    )

        self._publish_registry()

    def _spawn_car(self, sdf_filename: str, name: str, x: float, y: float, yaw: float = 0.0) -> bool:
        sdf_path = os.path.join(self.sdf_dir, sdf_filename)
        if not os.path.exists(sdf_path):
            self.get_logger().error(f'SDF not found: {sdf_path}')
            return False
        cmd = [
            'ros2', 'run', 'ros_gz_sim', 'create',
            '-file', sdf_path,
            '-name', name,
            '-x', str(x), '-y', str(y), '-z', str(self.z_spawn),
            '-Y', str(yaw),
        ]
        try:
            result = subprocess.run(
                cmd, capture_output=True, timeout=10.0, text=True,
            )
            return result.returncode == 0
        except subprocess.TimeoutExpired:
            self.get_logger().error(f'spawn timeout: {name}')
            return False

    def _publish_registry(self):
        msg = String()
        msg.data = json.dumps({'cars': self.spawned})
        self.registry_pub.publish(msg)
        self.get_logger().info(
            f'/cars/registry published: {len(self.spawned)} cars'
        )


def main(args=None):
    rclpy.init(args=args)
    node = CarSpawnerNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
