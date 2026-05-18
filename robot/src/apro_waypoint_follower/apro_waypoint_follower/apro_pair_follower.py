import math

import rclpy
from rclpy.node import Node
from rclpy.qos import (
    QoSDurabilityPolicy,
    QoSHistoryPolicy,
    QoSProfile,
    QoSReliabilityPolicy,
)

from geometry_msgs.msg import PoseWithCovarianceStamped, Twist
from std_msgs.msg import Bool, Float32

from apro_interfaces.msg import PairRole, PairRotation

from .geometry_utils import normalize_angle, quaternion_to_yaw


def compute_pair_rotation_cmd(
    current_pose, rotation_center, target_yaw, rotation_omega, yaw_tolerance,
):
    """ADR-0019 v2 — 임의 회전축 주위 원호 운동.

    Args:
        current_pose: (x, y, yaw) in world frame
        rotation_center: (xR, yR) in world frame — 회전축
        target_yaw: 목표 yaw (rad)
        rotation_omega: 회전 각속도 magnitude (양수)
        yaw_tolerance: 회전 완료 임계 (rad)

    Returns:
        (vx, vy, omega, done) — robot body frame.
    """
    xL, yL, yawL = current_pose
    xR, yR = rotation_center

    yaw_err = normalize_angle(target_yaw - yawL)
    if abs(yaw_err) < yaw_tolerance:
        return (0.0, 0.0, 0.0, True)

    omega_signed = rotation_omega if yaw_err > 0 else -rotation_omega

    # 회전축 → robot 벡터 (world frame)
    rx = xL - xR
    ry = yL - yR

    # robot 속도 (world frame): omega × r (perpendicular)
    v_world_x = -omega_signed * ry
    v_world_y = omega_signed * rx

    # body frame 변환
    vx_body = v_world_x * math.cos(yawL) + v_world_y * math.sin(yawL)
    vy_body = -v_world_x * math.sin(yawL) + v_world_y * math.cos(yawL)

    return (vx_body, vy_body, omega_signed, False)


def compute_pair_follower_cmd(
    self_pose, leader_pose, leader_cmd_vel, offset,
    k_lin, k_ang, max_lin, max_ang,
):
    """ADR-0018 Pair Follower controller — feedforward + P feedback.

    Returns (vx, vy, omega) in self body frame.
    """
    xS, yS, yawS = self_pose
    xL, yL, yawL = leader_pose

    target_x = xL - offset * math.cos(yawL)
    target_y = yL - offset * math.sin(yawL)

    dx = target_x - xS
    dy = target_y - yS
    err_x_body = dx * math.cos(yawS) + dy * math.sin(yawS)
    err_y_body = -dx * math.sin(yawS) + dy * math.cos(yawS)

    ff_vx, ff_vy, ff_omega = leader_cmd_vel
    vx = ff_vx + k_lin * err_x_body
    vy = ff_vy + k_lin * err_y_body
    yaw_err = normalize_angle(yawL - yawS)
    omega = ff_omega + k_ang * yaw_err

    vx = max(-max_lin, min(max_lin, vx))
    vy = max(-max_lin, min(max_lin, vy))
    omega = max(-max_ang, min(max_ang, omega))

    return (vx, vy, omega)


class PairFollower(Node):
    """ADR-0017 Model Y — leader 본체 frame 기준 (-offset, 0)에 self 유지.
    ADR-0019 회전 모드 — /pair/rotation 받으면 자체 회전 컨트롤러로 분기."""

    def __init__(self):
        super().__init__('apro_pair_follower')

        self.declare_parameter('robot_id', 'robot2')
        self.declare_parameter('pair_follower_offset', 0.45)
        self.declare_parameter('k_linear', 1.5)
        self.declare_parameter('k_angular', 1.5)
        self.declare_parameter('max_linear_velocity', 0.5)
        self.declare_parameter('max_angular_velocity', 1.5)
        self.declare_parameter('control_frequency', 20.0)

        self.robot_id = self.get_parameter('robot_id').value
        self.offset = self.get_parameter('pair_follower_offset').value
        self.k_lin = self.get_parameter('k_linear').value
        self.k_ang = self.get_parameter('k_angular').value
        self.max_lin = self.get_parameter('max_linear_velocity').value
        self.max_ang = self.get_parameter('max_angular_velocity').value
        freq = self.get_parameter('control_frequency').value

        self.is_leader = True
        self.self_pose = None
        self.leader_pose = None
        self.leader_cmd_vel = (0.0, 0.0, 0.0)

        self.rotation_active = False
        self.rotation_center = (0.0, 0.0)
        self.rotation_omega = 0.0

        cmd_qos = QoSProfile(
            reliability=QoSReliabilityPolicy.RELIABLE,
            history=QoSHistoryPolicy.KEEP_LAST,
            depth=1,
        )
        pose_qos = QoSProfile(
            reliability=QoSReliabilityPolicy.RELIABLE,
            history=QoSHistoryPolicy.KEEP_LAST,
            depth=10,
        )
        role_qos = QoSProfile(
            reliability=QoSReliabilityPolicy.RELIABLE,
            durability=QoSDurabilityPolicy.TRANSIENT_LOCAL,
            history=QoSHistoryPolicy.KEEP_LAST,
            depth=1,
        )

        self.cmd_pub = self.create_publisher(Twist, 'cmd_vel', cmd_qos)
        self.self_pose_sub = self.create_subscription(
            PoseWithCovarianceStamped, 'amcl_pose', self._on_self_pose, pose_qos
        )
        self.leader_pose_sub = self.create_subscription(
            PoseWithCovarianceStamped, '/pair/leader_pose', self._on_leader_pose, pose_qos
        )
        self.role_sub = self.create_subscription(
            PairRole, '/pair/role', self._on_pair_role, role_qos
        )
        self.leader_cmd_vel_sub = self.create_subscription(
            Twist, '/pair/leader_cmd_vel', self._on_leader_cmd_vel, cmd_qos
        )
        self.rotation_sub = self.create_subscription(
            PairRotation, '/pair/rotation', self._on_rotation, cmd_qos
        )

        self.timer = self.create_timer(1.0 / freq, self._control_loop)

        # ── Task 300: 페어 거리 동적 갱신 ──
        # 정렬 SUCCESS 직후 1회 측정: self↔leader map 좌표 거리
        # → /pair/wheelbase 발행 (latched) + 자체 offset 갱신
        # 측정 시점은 leader 안정 대기 위해 self_align_done=True 수신 후 0.5초.
        self._wheelbase_measured = False
        self._wheelbase_timer = None

        wheelbase_qos = QoSProfile(
            reliability=QoSReliabilityPolicy.RELIABLE,
            durability=QoSDurabilityPolicy.TRANSIENT_LOCAL,
            history=QoSHistoryPolicy.KEEP_LAST,
            depth=1,
        )
        self.create_subscription(
            Bool, '/pair/self_align_done',
            self._on_self_align_done, 10,
        )
        self.pub_wheelbase = self.create_publisher(
            Float32, '/pair/wheelbase', wheelbase_qos,
        )
        self.create_subscription(
            Float32, '/pair/wheelbase',
            self._on_wheelbase, wheelbase_qos,
        )

        self.get_logger().info(
            f'apro_pair_follower started '
            f'(robot_id={self.robot_id}, offset={self.offset:.2f}m, '
            f'K_lin={self.k_lin:.1f}, K_ang={self.k_ang:.1f})'
        )

    def _on_pair_role(self, msg: PairRole):
        new_is_leader = (msg.leader_id == self.robot_id)
        if new_is_leader != self.is_leader:
            role = 'leader (idle)' if new_is_leader else 'follower (active)'
            self.get_logger().info(
                f'Pair role updated: robot_id={self.robot_id} -> {role}'
            )
        self.is_leader = new_is_leader

    def _on_self_pose(self, msg: PoseWithCovarianceStamped):
        x = msg.pose.pose.position.x
        y = msg.pose.pose.position.y
        q = msg.pose.pose.orientation
        self.self_pose = (x, y, quaternion_to_yaw(q.x, q.y, q.z, q.w))

    def _on_leader_pose(self, msg: PoseWithCovarianceStamped):
        x = msg.pose.pose.position.x
        y = msg.pose.pose.position.y
        q = msg.pose.pose.orientation
        self.leader_pose = (x, y, quaternion_to_yaw(q.x, q.y, q.z, q.w))

    def _on_leader_cmd_vel(self, msg: Twist):
        self.leader_cmd_vel = (msg.linear.x, msg.linear.y, msg.angular.z)

    def _on_rotation(self, msg: PairRotation):
        was_active = self.rotation_active
        self.rotation_active = msg.active
        self.rotation_center = (msg.center_x, msg.center_y)
        self.rotation_omega = msg.omega
        if msg.active != was_active:
            mode = 'rotation mode' if msg.active else 'normal mode'
            self.get_logger().info(
                f'Pair {self.robot_id}: -> {mode} '
                f'(center=({msg.center_x:.2f}, {msg.center_y:.2f}), omega={msg.omega:.2f})'
            )

    # ─────────────── Task 300: wheelbase 측정 ───────────────

    def _on_self_align_done(self, msg: Bool):
        if not msg.data or self._wheelbase_measured:
            return
        self._wheelbase_measured = True
        # leader 안정 대기 0.5초 — leader 가 자기 정렬 마무리 후 정지 상태
        self._wheelbase_timer = self.create_timer(0.5, self._measure_wheelbase)

    def _measure_wheelbase(self):
        if self._wheelbase_timer is not None:
            self._wheelbase_timer.cancel()
            self.destroy_timer(self._wheelbase_timer)
            self._wheelbase_timer = None

        if self.self_pose is None or self.leader_pose is None:
            self.get_logger().warning(
                'wheelbase 측정 실패: self_pose 또는 leader_pose 없음 '
                f'(self={self.self_pose}, leader={self.leader_pose})'
            )
            self._wheelbase_measured = False  # 다음 SUCCESS 에 재시도
            return

        sx, sy, _ = self.self_pose
        lx, ly, _ = self.leader_pose
        dist = math.hypot(lx - sx, ly - sy)

        out = Float32()
        out.data = float(dist)
        self.pub_wheelbase.publish(out)

        prev_offset = self.offset
        self.offset = float(dist)
        self.get_logger().info(
            f'/pair/wheelbase published: {dist:.3f}m '
            f'(self.offset {prev_offset:.3f} → {self.offset:.3f})'
        )

    def _on_wheelbase(self, msg: Float32):
        # 자기 발행값도 받음 — _measure_wheelbase 에서 이미 set 한 값과 동일하지만
        # 다른 노드(leader follower_node)와 일관 처리 위해 갱신.
        if abs(self.offset - msg.data) < 1e-3:
            return
        prev = self.offset
        self.offset = float(msg.data)
        self.get_logger().info(
            f'/pair/wheelbase received: {msg.data:.3f}m '
            f'(self.offset {prev:.3f} → {self.offset:.3f})'
        )

    def _control_loop(self):
        if self.is_leader:
            return
        if self.self_pose is None:
            return

        if self.rotation_active and self.leader_pose is not None:
            self._publish_rotation_cmd()
            return

        if self.leader_pose is None:
            return

        vx, vy, omega = compute_pair_follower_cmd(
            self.self_pose, self.leader_pose, self.leader_cmd_vel,
            self.offset, self.k_lin, self.k_ang,
            self.max_lin, self.max_ang,
        )

        msg = Twist()
        msg.linear.x = float(vx)
        msg.linear.y = float(vy)
        msg.angular.z = float(omega)
        self.cmd_pub.publish(msg)

    def _publish_rotation_cmd(self):
        xS, yS, yawS = self.self_pose
        xR, yR = self.rotation_center
        omega = self.rotation_omega

        rx = xS - xR
        ry = yS - yR

        v_world_x = -omega * ry
        v_world_y = omega * rx

        vx = v_world_x * math.cos(yawS) + v_world_y * math.sin(yawS)
        vy = -v_world_x * math.sin(yawS) + v_world_y * math.cos(yawS)

        # yaw P 보정 (leader yaw 따라감)
        yawL = self.leader_pose[2]
        yaw_err = normalize_angle(yawL - yawS)
        omega_corrected = omega + self.k_ang * yaw_err

        vx = max(-self.max_lin, min(self.max_lin, vx))
        vy = max(-self.max_lin, min(self.max_lin, vy))
        omega_corrected = max(-self.max_ang, min(self.max_ang, omega_corrected))

        msg = Twist()
        msg.linear.x = float(vx)
        msg.linear.y = float(vy)
        msg.angular.z = float(omega_corrected)
        self.cmd_pub.publish(msg)


def main(args=None):
    rclpy.init(args=args)
    node = PairFollower()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
