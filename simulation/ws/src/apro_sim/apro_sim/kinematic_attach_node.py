"""차량 키네매틱 attach/detach — Task 5 (gz.transport 빠른 호출).

이전 subprocess 방식은 호출당 ~50ms 소요 → 20Hz 도 따라가지 못함 → 차량 lag.
gz.transport Python 바인딩 사용 시 ~1ms → 60Hz 도 여유.

gz.transport13 (Gazebo Harmonic) 패키지 필요:
  sudo apt install python3-gz-transport13 python3-gz-msgs10

설치 안 돼있으면 subprocess fallback (느림).

상태:
  DETACHED — 차량 위치 안 건드림
  ATTACHED — 매 tick (60Hz) pair_center 에 텔레포트
"""
import json
import math
import subprocess

import rclpy
from rclpy.node import Node
from rclpy.qos import (
    QoSDurabilityPolicy,
    QoSHistoryPolicy,
    QoSProfile,
    QoSReliabilityPolicy,
)

from geometry_msgs.msg import PoseWithCovarianceStamped
from std_msgs.msg import Bool, String


# gz.transport Python 우선 사용, 실패 시 subprocess fallback
GZ_TRANSPORT_AVAILABLE = False
try:
    from gz.transport13 import Node as GzNode
    from gz.msgs10.pose_pb2 import Pose as GzPose
    from gz.msgs10.boolean_pb2 import Boolean as GzBoolean
    GZ_TRANSPORT_AVAILABLE = True
except ImportError:
    pass


def _quat_to_yaw(qx, qy, qz, qw):
    siny_cosp = 2 * (qw * qz + qx * qy)
    cosy_cosp = 1 - 2 * (qy * qy + qz * qz)
    return math.atan2(siny_cosp, cosy_cosp)


def _yaw_to_quat(yaw):
    return (0.0, 0.0, math.sin(yaw / 2.0), math.cos(yaw / 2.0))


class KinematicAttachNode(Node):

    def __init__(self):
        super().__init__('kinematic_attach_node')

        self.declare_parameter('world_name', 'parking')
        # 단일 차량 (역호환) — car_name 만 주면 단일 attach.
        self.declare_parameter('car_name', 'car')
        # 다수 차량 — car_names + 각 알려진 spawn 좌표 (x,y) 리스트로 매칭.
        #   parallel list: car_names[i] 의 위치 = (car_positions_x[i], car_positions_y[i])
        self.declare_parameter('car_names', [''])
        self.declare_parameter('car_positions_x', [0.0])
        self.declare_parameter('car_positions_y', [0.0])
        self.declare_parameter('attach_max_distance', 0.5)  # 페어 ~ 차량 거리 임계 (m)
        self.declare_parameter('z_offset', 0.20)
        self.declare_parameter('update_rate', 60.0)
        self.declare_parameter('leader_pose_topic', '/robot1/amcl_pose')
        self.declare_parameter('follower_pose_topic', '/robot2/amcl_pose')
        self.declare_parameter('lift_cmd_topic', '/lift_cmd')
        self.declare_parameter('attach_delay_sec', 1.5)

        self.world_name = self.get_parameter('world_name').value
        single_name = self.get_parameter('car_name').value
        names = list(self.get_parameter('car_names').value)
        xs = list(self.get_parameter('car_positions_x').value)
        ys = list(self.get_parameter('car_positions_y').value)
        self.attach_max_distance = self.get_parameter('attach_max_distance').value
        self.z_offset = self.get_parameter('z_offset').value
        rate = self.get_parameter('update_rate').value
        leader_topic = self.get_parameter('leader_pose_topic').value
        follower_topic = self.get_parameter('follower_pose_topic').value
        cmd_topic = self.get_parameter('lift_cmd_topic').value
        self.attach_delay = self.get_parameter('attach_delay_sec').value

        # 차량 목록 빌드: car_names 가 비어있으면 single car_name 사용 (역호환).
        # car_positions 는 spawn 시 알려진 (x,y). attach 후엔 페어 위치로 업데이트.
        self.cars = {}   # name -> [x, y] (mutable, attach 후 갱신)
        if names and names[0]:
            for i, name in enumerate(names):
                if not name:
                    continue
                x = xs[i] if i < len(xs) else 0.0
                y = ys[i] if i < len(ys) else 0.0
                self.cars[name] = [x, y]
        else:
            self.cars[single_name] = [0.0, 0.0]

        self.attached_car = None  # 현재 attach 된 차량 name
        self.pending_attach_until = None
        self.leader_pose = None
        self.follower_pose = None

        # gz.transport Node 초기화 (fast path)
        self.gz_node = None
        self.gz_service = f'/world/{self.world_name}/set_pose'
        if GZ_TRANSPORT_AVAILABLE:
            self.gz_node = GzNode()
            self.get_logger().info('gz.transport Python 사용 (fast, ~1ms/call)')
        else:
            self.get_logger().warn(
                'gz.transport Python 미설치 — subprocess fallback (~50ms/call). '
                'sudo apt install python3-gz-transport13 python3-gz-msgs10 권장.'
            )

        pose_qos = QoSProfile(
            reliability=QoSReliabilityPolicy.RELIABLE,
            history=QoSHistoryPolicy.KEEP_LAST,
            depth=10,
        )

        self.create_subscription(
            PoseWithCovarianceStamped, leader_topic, self._on_leader_pose, pose_qos,
        )
        self.create_subscription(
            PoseWithCovarianceStamped, follower_topic, self._on_follower_pose, pose_qos,
        )
        self.create_subscription(Bool, cmd_topic, self._on_cmd, 10)

        # car_spawner 에서 발행하는 /cars/registry (latched) 구독 — 차량 목록 동적 갱신
        registry_qos = QoSProfile(
            reliability=QoSReliabilityPolicy.RELIABLE,
            durability=QoSDurabilityPolicy.TRANSIENT_LOCAL,
            history=QoSHistoryPolicy.KEEP_LAST,
            depth=1,
        )
        self.create_subscription(
            String, '/cars/registry', self._on_registry, registry_qos,
        )

        self.timer = self.create_timer(1.0 / rate, self._tick)

        self.get_logger().info(
            f'kinematic_attach_node ready (rate={rate}Hz, world={self.world_name}, '
            f'cars={list(self.cars.keys())}, gz_transport={GZ_TRANSPORT_AVAILABLE})'
        )

    def _on_registry(self, msg: String):
        """car_spawner 가 발행한 차량 목록 수신 → self.cars 갱신.

        형식: {"cars": [{"name": "car_P4_4", "x": -3.075, "y": -3.475}, ...]}
        attach 중인 차량은 유지.
        """
        try:
            data = json.loads(msg.data)
        except json.JSONDecodeError as e:
            self.get_logger().warn(f'/cars/registry JSON 파싱 실패: {e}')
            return
        new_cars = {}
        for c in data.get('cars', []):
            name = c.get('name')
            if not name:
                continue
            new_cars[name] = [float(c.get('x', 0.0)), float(c.get('y', 0.0))]
        # 기존 attach 중인 차량은 위치 유지 (등록부에 없을 수도 있음)
        if self.attached_car and self.attached_car in self.cars:
            new_cars.setdefault(self.attached_car, self.cars[self.attached_car])
        self.cars = new_cars
        self.get_logger().info(
            f'/cars/registry 갱신 — 총 {len(self.cars)}대 ({list(self.cars.keys())})'
        )

    def _on_leader_pose(self, msg):
        p = msg.pose.pose.position
        q = msg.pose.pose.orientation
        self.leader_pose = (p.x, p.y, _quat_to_yaw(q.x, q.y, q.z, q.w))

    def _on_follower_pose(self, msg):
        p = msg.pose.pose.position
        q = msg.pose.pose.orientation
        self.follower_pose = (p.x, p.y, _quat_to_yaw(q.x, q.y, q.z, q.w))

    def _on_cmd(self, msg: Bool):
        # VDA5050 호환: True=lift(attach), False=lower(detach)
        if msg.data:
            if self.attached_car is None and self.pending_attach_until is None:
                now = self.get_clock().now().nanoseconds / 1e9
                self.pending_attach_until = now + self.attach_delay
                self.get_logger().info(
                    f'LIFT 명령 수신 — 그리퍼 닫힘 대기 ({self.attach_delay:.1f}s 후 attach)'
                )
        else:
            if self.attached_car is not None:
                # 차량 마지막 위치를 cars 맵에 갱신 (다음 attach 후보로)
                if self.leader_pose and self.follower_pose:
                    cx = (self.leader_pose[0] + self.follower_pose[0]) / 2
                    cy = (self.leader_pose[1] + self.follower_pose[1]) / 2
                    self.cars[self.attached_car] = [cx, cy]
                self.get_logger().info(
                    f'LOWER — 차량 detach ({self.attached_car} 현재 위치에 남음)'
                )
                self.attached_car = None
                self.pending_attach_until = None

    def _find_closest_car(self):
        """페어 midpoint 와 가장 가까운 차량 name 반환 (임계 이내)."""
        if not (self.leader_pose and self.follower_pose):
            return None
        cx = (self.leader_pose[0] + self.follower_pose[0]) / 2
        cy = (self.leader_pose[1] + self.follower_pose[1]) / 2
        best_name = None
        best_d2 = self.attach_max_distance * self.attach_max_distance
        for name, (x, y) in self.cars.items():
            d2 = (x - cx) ** 2 + (y - cy) ** 2
            if d2 < best_d2:
                best_d2 = d2
                best_name = name
        return best_name

    def _pair_center(self):
        if self.leader_pose and self.follower_pose:
            lx, ly, lyaw = self.leader_pose
            fx, fy, _ = self.follower_pose
            # 차량 장축 = 페어 분리축 (follower → leader 방향).
            # leader_yaw (facing) 사용 시 모션 방향과 90° 어긋남 +
            # ±π 경계에서 visual flip 발생.
            car_yaw = math.atan2(ly - fy, lx - fx)
            return ((lx + fx) / 2, (ly + fy) / 2, car_yaw)
        if self.leader_pose:
            return self.leader_pose
        if self.follower_pose:
            return self.follower_pose
        return None

    def _tick(self):
        # 1) 대기 중인 LIFT — 지연 끝나면 가장 가까운 차량 선택해서 attach
        if self.pending_attach_until is not None and self.attached_car is None:
            now = self.get_clock().now().nanoseconds / 1e9
            if now >= self.pending_attach_until:
                target = self._find_closest_car()
                if target is None:
                    self.get_logger().warn(
                        f'LIFT 무시 — 페어 근처 차량 없음 (임계 {self.attach_max_distance}m)'
                    )
                    self.pending_attach_until = None
                else:
                    self.attached_car = target
                    self.pending_attach_until = None
                    self.get_logger().info(
                        f'ATTACH 완료 — 차량 [{target}] 페어와 동기 운반 시작'
                    )

        if self.attached_car is None:
            return
        center = self._pair_center()
        if center is None:
            return
        x, y, yaw = center
        self._set_car_pose(self.attached_car, x, y, yaw)

    def _set_car_pose(self, car_name, x, y, yaw):
        _, _, qz, qw = _yaw_to_quat(yaw)
        if self.gz_node is not None:
            # gz.transport 직접 호출 (빠름)
            req = GzPose()
            req.name = car_name
            req.position.x = float(x)
            req.position.y = float(y)
            req.position.z = float(self.z_offset)
            req.orientation.x = 0.0
            req.orientation.y = 0.0
            req.orientation.z = float(qz)
            req.orientation.w = float(qw)
            # API: node.request(service, req, req_type, rep_type, timeout_ms) → (result, response)
            try:
                self.gz_node.request(
                    self.gz_service, req, GzPose, GzBoolean, 200
                )
            except Exception as e:
                self.get_logger().warn(f'gz.transport request 실패: {e}', throttle_duration_sec=2.0)
        else:
            # subprocess fallback (느림)
            req = (
                f'name: "{car_name}", '
                f'position: {{x: {x:.4f}, y: {y:.4f}, z: {self.z_offset:.4f}}}, '
                f'orientation: {{x: 0, y: 0, z: {qz:.6f}, w: {qw:.6f}}}'
            )
            try:
                subprocess.run(
                    [
                        'gz', 'service', '-s', self.gz_service,
                        '--reqtype', 'gz.msgs.Pose',
                        '--reptype', 'gz.msgs.Boolean',
                        '--timeout', '100', '--req', req,
                    ],
                    capture_output=True, timeout=0.5,
                )
            except subprocess.TimeoutExpired:
                pass


def main(args=None):
    rclpy.init(args=args)
    node = KinematicAttachNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
