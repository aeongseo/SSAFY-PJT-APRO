"""BE 주차 현황 기반 차량 자동 spawn.

흐름:
1. 시뮬 시작 시 BE REST API 조회: GET /api/v1/parking/records?parking_status=parked
2. 각 record 의 slot_code → 좌표 변환 (builder.py 로직 재구현)
3. 랜덤 모델 (EV6/GV70/Model3) 로 gz_sim create 호출
4. spawn 결과를 /cars/registry 토픽 (JSON string) 으로 publish
   → kinematic_attach 가 subscribe 해서 차량 목록 동적 갱신

slot_code 형식: "P{row}-{col}" (예: "P4-4")
"""
import json
import os
import random
import subprocess
import urllib.error
import urllib.request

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


def _slot_position(slot_code: str) -> tuple[float, float] | None:
    """slot_code (예: 'P4-4') → (x, y) 변환.

    builder.py 의 build_node_specs 로직 미러.
    """
    try:
        group, idx_str = slot_code.split('-')
        i = int(idx_str) - 1   # 1-indexed → 0-indexed
    except ValueError:
        return None
    if not (0 <= i < PARKING_COLS):
        return None

    C = PARKING_COLS
    x = -(C - 1 - i) * SLOT_COL_GAP_M - SLOT_CX_GAP_M - CX_ZX_GAP_M

    y_p1 = P_AISLE_GAP_M
    y_p2 = -P_AISLE_GAP_M
    y_p3 = y_p2 - P2_P3_GAP_M
    y_aisle2 = y_p3 - P_AISLE_GAP_M
    y_p4 = y_aisle2 - P_AISLE_GAP_M
    y_map = {'P1': y_p1, 'P2': y_p2, 'P3': y_p3, 'P4': y_p4}
    if group not in y_map:
        return None
    return (x, y_map[group])


class CarSpawnerNode(Node):

    def __init__(self):
        super().__init__('car_spawner')

        self.declare_parameter('be_base_url', 'http://k14a109.p.ssafy.io:8000')
        self.declare_parameter('world_name', 'parking')
        self.declare_parameter(
            'parked_sdfs',
            [
                'car_ev6.sdf',
                'car_gv70.sdf',
                'car_model3.sdf',
            ],
        )
        self.declare_parameter('sdf_dir', '')   # share/apro_sim/worlds
        self.declare_parameter('z_spawn', 0.20)
        self.declare_parameter('startup_delay_sec', 5.0)

        self.be_base = self.get_parameter('be_base_url').value.rstrip('/')
        self.world_name = self.get_parameter('world_name').value
        self.parked_sdfs = list(self.get_parameter('parked_sdfs').value)
        self.sdf_dir = self.get_parameter('sdf_dir').value
        self.z_spawn = self.get_parameter('z_spawn').value
        startup_delay = self.get_parameter('startup_delay_sec').value

        # latched 토픽: kinematic_attach 가 늦게 시작해도 마지막 메시지 받음
        reg_qos = QoSProfile(
            reliability=QoSReliabilityPolicy.RELIABLE,
            durability=QoSDurabilityPolicy.TRANSIENT_LOCAL,
            history=QoSHistoryPolicy.KEEP_LAST,
            depth=1,
        )
        self.registry_pub = self.create_publisher(
            String, '/cars/registry', reg_qos,
        )

        self.spawned: list[dict] = []   # [{name, x, y}, ...]

        # 시작 지연 후 1회 spawn (Gazebo + BE 준비 대기)
        self.timer = self.create_timer(startup_delay, self._run_once)
        self.get_logger().info(
            f'car_spawner ready — BE={self.be_base}, '
            f'startup delay {startup_delay}s'
        )

    def _run_once(self):
        self.timer.cancel()
        try:
            records = self._fetch_parked_records()
        except Exception as e:
            self.get_logger().error(f'BE REST 조회 실패: {e}')
            self._publish_registry()
            return

        self.get_logger().info(f'BE 응답: {len(records)} parked records')
        for rec in records:
            slot_code = rec.get('slot_code')
            if not slot_code:
                continue
            pos = _slot_position(slot_code)
            if pos is None:
                self.get_logger().warn(f'slot_code {slot_code} 좌표 변환 실패')
                continue
            x, y = pos
            sdf = random.choice(self.parked_sdfs)
            name = f'car_{slot_code.replace("-", "_")}'   # car_P4_4
            ok = self._spawn_car(sdf, name, x, y)
            if ok:
                self.spawned.append({'name': name, 'x': x, 'y': y})
                self.get_logger().info(
                    f'spawn {name} ({sdf}) at ({x:.3f}, {y:.3f})'
                )

        self._publish_registry()

    def _fetch_parked_records(self) -> list[dict]:
        """BE 에서 슬롯에 실재하는 차량 record 조회.

        - parked: 정상 주차 중
        - retrieve_requested: 출차 요청 들어왔으나 아직 슬롯에 있음
        둘 다 슬롯에 차량 있음 → 시뮬 spawn 대상.
        """
        records = []
        for status in ('parked', 'retrieve_requested'):
            url = f'{self.be_base}/api/v1/parking/records?status={status}'
            try:
                with urllib.request.urlopen(url, timeout=5.0) as resp:
                    data = json.loads(resp.read().decode('utf-8'))
                if isinstance(data, dict):
                    items = data.get('records') or data.get('items') or []
                else:
                    items = data
                records.extend(items)
            except Exception as e:
                self.get_logger().warn(f'fetch {status} 실패: {e}')
        return records

    def _spawn_car(self, sdf_filename: str, name: str, x: float, y: float) -> bool:
        """Gazebo gz service 로 차량 spawn."""
        sdf_path = os.path.join(self.sdf_dir, sdf_filename)
        if not os.path.exists(sdf_path):
            self.get_logger().error(f'SDF not found: {sdf_path}')
            return False

        # gz topic 보다 ros_gz_sim 의 service 가 안정. 단 subprocess 로 직접 호출.
        cmd = [
            'ros2', 'run', 'ros_gz_sim', 'create',
            '-file', sdf_path,
            '-name', name,
            '-x', str(x), '-y', str(y), '-z', str(self.z_spawn),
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
        """현재 spawn 된 차량 목록을 /cars/registry 로 발행 (latched)."""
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
