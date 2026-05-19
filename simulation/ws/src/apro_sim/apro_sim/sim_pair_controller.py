"""페어 컨트롤러 v3 — 3-mode + 슬롯 egress REVERSE 우선.

가정:
  - 페어는 **항상** 결합 (독립 모드 없음)
  - 3 모드 만: FORWARD / REVERSE / ROTATE
  - 기준: 두 로봇 중점 (pair_center)
  - ROTATE 는 pair_center 주위 공전 (각 로봇이 body 좌표 strafe + omega)

발행 (per robot):
  - leader.cmd_vel: FORWARD/REVERSE = (vx, 0, 0), ROTATE = (0, +r*omega, omega)
  - follower.cmd_vel: FORWARD/REVERSE = (vx, 0, 0), ROTATE = (0, -r*omega, omega)
  - r = pair_axis_distance = 0.225m

알고리즘 (v3 변경):
  WaypointPath 받음 → 각 segment 별로 yaw_err 평가:
    - |yaw_err| > reverse_threshold (기본 135°) → REVERSE (회전 없이 후진)
      → 슬롯 진출입처럼 좁은 공간에서 180° 회전 못하는 상황 자동 처리
    - yaw_tol < |yaw_err| ≤ reverse_threshold → ROTATE 로 yaw 정렬
    - |yaw_err| ≤ yaw_tol → FORWARD
  도달 시 다음 waypoint.

waypoint 좌표는 pair_center 기준 (graph 노드 좌표 그대로).
"""
import math

import rclpy
from rclpy.node import Node
from rclpy.qos import (
    QoSHistoryPolicy,
    QoSProfile,
    QoSReliabilityPolicy,
)

from geometry_msgs.msg import PoseWithCovarianceStamped, Twist
from std_msgs.msg import String

from apro_interfaces.msg import Waypoint, WaypointPath


def _quat_to_yaw(qx, qy, qz, qw):
    siny_cosp = 2 * (qw * qz + qx * qy)
    cosy_cosp = 1 - 2 * (qy * qy + qz * qz)
    return math.atan2(siny_cosp, cosy_cosp)


def _normalize_angle(a):
    while a > math.pi:
        a -= 2 * math.pi
    while a < -math.pi:
        a += 2 * math.pi
    return a


class SimPairController(Node):

    MODE_IDLE = 'idle'
    MODE_FORWARD = 'forward'
    MODE_REVERSE = 'reverse'
    MODE_ROTATE = 'rotate'

    def __init__(self):
        super().__init__('sim_pair_controller')

        self.declare_parameter('linear_velocity', 0.2)
        self.declare_parameter('angular_velocity', 0.5)
        self.declare_parameter('position_tolerance', 0.10)
        self.declare_parameter('yaw_tolerance', 0.05)
        # |yaw_err| 가 이보다 크면 ROTATE 대신 REVERSE. 기본 135° (3π/4).
        # 슬롯에서 180° 회전 불가 시 자동 후진 우회.
        self.declare_parameter('reverse_yaw_threshold', 3 * math.pi / 4)
        self.declare_parameter('pair_axis_distance', 0.225)
        self.declare_parameter('control_frequency', 20.0)
        self.declare_parameter('leader_pose_topic', '/robot1/amcl_pose')
        self.declare_parameter('follower_pose_topic', '/robot2/amcl_pose')
        self.declare_parameter('leader_cmd_topic', '/robot1/cmd_vel')
        self.declare_parameter('follower_cmd_topic', '/robot2/cmd_vel')
        self.declare_parameter('path_topic', '/pair/path')
        self.declare_parameter('status_topic', '/pair/status')

        self.v_lin = self.get_parameter('linear_velocity').value
        self.v_ang = self.get_parameter('angular_velocity').value
        self.pos_tol = self.get_parameter('position_tolerance').value
        self.yaw_tol = self.get_parameter('yaw_tolerance').value
        self.reverse_threshold = self.get_parameter('reverse_yaw_threshold').value
        self.r = self.get_parameter('pair_axis_distance').value
        rate = self.get_parameter('control_frequency').value
        leader_pose_topic = self.get_parameter('leader_pose_topic').value
        follower_pose_topic = self.get_parameter('follower_pose_topic').value
        leader_cmd_topic = self.get_parameter('leader_cmd_topic').value
        follower_cmd_topic = self.get_parameter('follower_cmd_topic').value
        path_topic = self.get_parameter('path_topic').value
        status_topic = self.get_parameter('status_topic').value

        self.current_path = None
        self.path_reverse = False  # WaypointPath.reverse — 페어 물리적 후진 여부
        self.wp_index = 0
        self.leader_pose = None
        self.follower_pose = None
        # ROTATE 중 lock 된 target_yaw — 안정성 (재계산 시 드리프트 추적 방지)
        self.locked_target_yaw = None

        pose_qos = QoSProfile(
            reliability=QoSReliabilityPolicy.RELIABLE,
            history=QoSHistoryPolicy.KEEP_LAST,
            depth=10,
        )
        # path: RELIABLE + VOLATILE — apro_mqtt_bridge default publisher 와 매칭.
        # (이전 TRANSIENT_LOCAL 은 test_path_publisher --once late-join 대응이었지만
        #  MQTT bridge 가 publisher 라 mqtt 가 재전송 보장)
        path_qos = QoSProfile(
            reliability=QoSReliabilityPolicy.RELIABLE,
            history=QoSHistoryPolicy.KEEP_LAST,
            depth=10,
        )

        self.create_subscription(
            PoseWithCovarianceStamped, leader_pose_topic, self._on_leader_pose, pose_qos,
        )
        self.create_subscription(
            PoseWithCovarianceStamped, follower_pose_topic, self._on_follower_pose, pose_qos,
        )
        self.create_subscription(WaypointPath, path_topic, self._on_path, path_qos)

        self.leader_cmd_pub = self.create_publisher(Twist, leader_cmd_topic, 10)
        self.follower_cmd_pub = self.create_publisher(Twist, follower_cmd_topic, 10)
        self.status_pub = self.create_publisher(String, status_topic, 10)

        self.create_timer(1.0 / rate, self._tick)

        self.get_logger().info(
            f'sim_pair_controller v2 ready '
            f'(v_lin={self.v_lin}, v_ang={self.v_ang}, r={self.r}, '
            f'leader={leader_pose_topic}, path={path_topic})'
        )

    def _on_leader_pose(self, msg):
        p = msg.pose.pose.position
        q = msg.pose.pose.orientation
        self.leader_pose = (p.x, p.y, _quat_to_yaw(q.x, q.y, q.z, q.w))

    def _on_follower_pose(self, msg):
        p = msg.pose.pose.position
        q = msg.pose.pose.orientation
        self.follower_pose = (p.x, p.y, _quat_to_yaw(q.x, q.y, q.z, q.w))

    def _on_path(self, msg: WaypointPath):
        if not msg.waypoints:
            return
        self.current_path = msg
        self.path_reverse = bool(msg.reverse)
        self.wp_index = 0
        self.locked_target_yaw = None
        self.get_logger().info(
            f'New path: order_id={msg.order_id}, {len(msg.waypoints)} waypoints, '
            f'reverse={self.path_reverse}'
        )

    def _pair_center(self):
        if self.leader_pose is None or self.follower_pose is None:
            return None
        lx, ly, lyaw = self.leader_pose
        fx, fy, _ = self.follower_pose
        return ((lx + fx) / 2.0, (ly + fy) / 2.0, lyaw)

    def _publish_zero(self):
        z = Twist()
        self.leader_cmd_pub.publish(z)
        self.follower_cmd_pub.publish(z)

    def _publish_pair_cmd(self, mode, vx=0.0, vy_leader=0.0, vy_follower=0.0, omega=0.0):
        """페어 모드별 cmd_vel 발행. ROTATE 시 vy_leader/vy_follower 가 다름."""
        leader = Twist()
        leader.linear.x = float(vx)
        leader.linear.y = float(vy_leader)
        leader.angular.z = float(omega)
        self.leader_cmd_pub.publish(leader)

        follower = Twist()
        follower.linear.x = float(vx)
        follower.linear.y = float(vy_follower)
        follower.angular.z = float(omega)
        self.follower_cmd_pub.publish(follower)

        s = String()
        s.data = f'{mode}|vx={vx:.2f} vy_l={vy_leader:.2f} vy_f={vy_follower:.2f} w={omega:.2f}'
        self.status_pub.publish(s)

    def _tick(self):
        center = self._pair_center()
        if center is None or self.current_path is None:
            self._publish_zero()
            return

        wps = self.current_path.waypoints
        if self.wp_index >= len(wps):
            self._publish_zero()
            return

        wp = wps[self.wp_index]
        if wp.action == Waypoint.ACTION_STOP:
            self._publish_zero()
            s = String(); s.data = f'{self.MODE_IDLE}|STOP arrived'
            self.status_pub.publish(s)
            self.get_logger().info('Path complete (STOP action)')
            self.current_path = None
            self.wp_index = 0
            return

        cx, cy, yaw = center
        dx = wp.pose.position.x - cx
        dy = wp.pose.position.y - cy
        dist = math.hypot(dx, dy)

        if dist < self.pos_tol:
            self.wp_index += 1
            self.locked_target_yaw = None  # 다음 waypoint 회전을 위해 unlock
            self._publish_zero()
            self.get_logger().info(
                f'Reached waypoint {wp.node_id} (dist={dist:.3f}), advancing to {self.wp_index}'
            )
            return

        # target_yaw 계산 — 첫 진입 시 lock.
        #   path_reverse=True 면 pair 가 물리적으로 후진해 target 도달해야 하므로
        #   yaw 는 target 반대 방향 (atan2 + π) 으로 회전 후 vx 음수로 구동.
        if self.locked_target_yaw is None:
            natural_yaw = math.atan2(dy, dx)
            if self.path_reverse:
                self.locked_target_yaw = _normalize_angle(natural_yaw + math.pi)
            else:
                self.locked_target_yaw = natural_yaw
            self.get_logger().info(
                f'New target waypoint {wp.node_id}: '
                f'target_yaw={math.degrees(self.locked_target_yaw):.1f}° '
                f'(natural={math.degrees(natural_yaw):.1f}°, reverse={self.path_reverse}), '
                f'dist={dist:.2f}m'
            )

        target_yaw = self.locked_target_yaw
        yaw_err = _normalize_angle(target_yaw - yaw)
        abs_err = abs(yaw_err)

        # 1) yaw 어긋남 → ROTATE 로 정렬
        if abs_err > self.yaw_tol:
            omega_sign = 1.0 if yaw_err > 0 else -1.0
            omega = omega_sign * self.v_ang
            vy_leader = self.r * omega
            vy_follower = -self.r * omega
            self._publish_pair_cmd(
                self.MODE_ROTATE,
                vx=0.0, vy_leader=vy_leader, vy_follower=vy_follower, omega=omega,
            )
            return

        # 2) yaw 정렬됨 → FORWARD (path_reverse 면 vx 음수 = 물리적 후진)
        vx = -self.v_lin if self.path_reverse else self.v_lin
        mode = self.MODE_REVERSE if self.path_reverse else self.MODE_FORWARD
        self._publish_pair_cmd(
            mode,
            vx=vx, vy_leader=0.0, vy_follower=0.0, omega=0.0,
        )


def main(args=None):
    rclpy.init(args=args)
    node = SimPairController()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
