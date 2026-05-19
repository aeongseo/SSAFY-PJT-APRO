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
import math
import subprocess

import rclpy
from rclpy.node import Node
from rclpy.qos import (
    QoSHistoryPolicy,
    QoSProfile,
    QoSReliabilityPolicy,
)

from geometry_msgs.msg import PoseWithCovarianceStamped
from std_msgs.msg import Bool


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
        self.declare_parameter('car_name', 'car')
        self.declare_parameter('z_offset', 0.20)
        self.declare_parameter('update_rate', 60.0)  # 60Hz 로 lag 최소화
        self.declare_parameter('leader_pose_topic', '/robot1/amcl_pose')
        self.declare_parameter('follower_pose_topic', '/robot2/amcl_pose')
        self.declare_parameter('lift_cmd_topic', '/lift_cmd')
        # LIFT 명령 → 실제 attach 까지 지연 (그리퍼 swing 모션 완료 대기).
        # 그리퍼 P-gain 100, π/2 swing → 약 0.6~1.0s. 안전마진 포함 1.5s.
        self.declare_parameter('attach_delay_sec', 1.5)

        self.world_name = self.get_parameter('world_name').value
        self.car_name = self.get_parameter('car_name').value
        self.z_offset = self.get_parameter('z_offset').value
        rate = self.get_parameter('update_rate').value
        leader_topic = self.get_parameter('leader_pose_topic').value
        follower_topic = self.get_parameter('follower_pose_topic').value
        cmd_topic = self.get_parameter('lift_cmd_topic').value
        self.attach_delay = self.get_parameter('attach_delay_sec').value

        self.attached = False
        self.pending_attach_until = None  # LIFT 받으면 (now + attach_delay) 저장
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
        self.timer = self.create_timer(1.0 / rate, self._tick)

        self.get_logger().info(
            f'kinematic_attach_node ready (rate={rate}Hz, world={self.world_name}, '
            f'car={self.car_name}, gz_transport={GZ_TRANSPORT_AVAILABLE})'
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
            if not self.attached and self.pending_attach_until is None:
                now = self.get_clock().now().nanoseconds / 1e9
                self.pending_attach_until = now + self.attach_delay
                self.get_logger().info(
                    f'LIFT 명령 수신 — 그리퍼 닫힘 대기 ({self.attach_delay:.1f}s 후 attach)'
                )
        else:
            if self.attached:
                self.attached = False
                self.pending_attach_until = None
                self.get_logger().info('LOWER — 차량 detach (현재 위치에 남음)')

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
        # 1) 대기 중인 LIFT — 지연 끝나면 attach 활성화
        if self.pending_attach_until is not None and not self.attached:
            now = self.get_clock().now().nanoseconds / 1e9
            if now >= self.pending_attach_until:
                self.attached = True
                self.pending_attach_until = None
                self.get_logger().info('ATTACH 완료 — 차량 페어와 동기 운반 시작')

        if not self.attached:
            return
        center = self._pair_center()
        if center is None:
            return
        x, y, yaw = center
        self._set_car_pose(x, y, yaw)

    def _set_car_pose(self, x, y, yaw):
        _, _, qz, qw = _yaw_to_quat(yaw)
        if self.gz_node is not None:
            # gz.transport 직접 호출 (빠름)
            req = GzPose()
            req.name = self.car_name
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
                f'name: "{self.car_name}", '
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
