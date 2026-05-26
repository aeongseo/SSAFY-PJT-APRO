import math

import rclpy
from rclpy.node import Node
from rclpy.qos import (
    QoSDurabilityPolicy,
    QoSHistoryPolicy,
    QoSProfile,
    QoSReliabilityPolicy,
)

from geometry_msgs.msg import PointStamped, PoseWithCovarianceStamped, Twist
from std_msgs.msg import Float32

from apro_interfaces.msg import (
    FollowerStatus,
    PairRole,
    PairRotation,
    Waypoint,
    WaypointPath,
)

from .apro_pair_follower import compute_pair_rotation_cmd
from .geometry_utils import euclidean_distance, quaternion_to_yaw
from .pure_pursuit import (
    compute_angular_velocity,
    find_lookahead_point_on_path,
    path_cross_track_error,
)


class WaypointFollower(Node):

    def __init__(self):
        super().__init__('apro_waypoint_follower')

        self.declare_parameter('lookahead_distance', 0.4)
        self.declare_parameter('target_linear_velocity', 0.2)
        self.declare_parameter('max_angular_velocity', 1.0)
        self.declare_parameter('goal_tolerance', 0.05)
        self.declare_parameter('waypoint_tolerance', 0.15)
        self.declare_parameter('cross_track_error_threshold', 0.30)
        self.declare_parameter('control_frequency', 20.0)
        self.declare_parameter('map_frame', 'map')
        self.declare_parameter('base_frame', 'base_link')
        self.declare_parameter('robot_id', 'robot1')
        self.declare_parameter('pair_axis_distance', 0.225)
        self.declare_parameter('rotation_omega', 0.5)
        self.declare_parameter('rotation_yaw_tolerance', 0.035)

        self.lookahead_distance = self.get_parameter('lookahead_distance').value
        self.target_linear_velocity = self.get_parameter('target_linear_velocity').value
        self.max_angular_velocity = self.get_parameter('max_angular_velocity').value
        self.goal_tolerance = self.get_parameter('goal_tolerance').value
        self.waypoint_tolerance = self.get_parameter('waypoint_tolerance').value
        self.cross_track_error_threshold = self.get_parameter('cross_track_error_threshold').value
        self.control_frequency = self.get_parameter('control_frequency').value
        self.map_frame = self.get_parameter('map_frame').value
        self.base_frame = self.get_parameter('base_frame').value
        self.robot_id = self.get_parameter('robot_id').value
        self.pair_axis_distance = self.get_parameter('pair_axis_distance').value
        self.rotation_omega = self.get_parameter('rotation_omega').value
        self.rotation_yaw_tolerance = self.get_parameter('rotation_yaw_tolerance').value

        self.state = FollowerStatus.STATE_IDLE
        self.current_path = None
        self.current_index = 0
        self.last_pose = None
        self.last_cross_track_error = 0.0
        self.reverse_mode = False
        self.is_leader = True

        path_qos = QoSProfile(
            reliability=QoSReliabilityPolicy.RELIABLE,
            durability=QoSDurabilityPolicy.TRANSIENT_LOCAL,
            history=QoSHistoryPolicy.KEEP_LAST,
            depth=1,
        )
        pose_qos = QoSProfile(
            reliability=QoSReliabilityPolicy.RELIABLE,
            history=QoSHistoryPolicy.KEEP_LAST,
            depth=10,
        )
        cmd_qos = QoSProfile(
            reliability=QoSReliabilityPolicy.RELIABLE,
            history=QoSHistoryPolicy.KEEP_LAST,
            depth=1,
        )
        status_qos = QoSProfile(
            reliability=QoSReliabilityPolicy.RELIABLE,
            history=QoSHistoryPolicy.KEEP_LAST,
            depth=10,
        )
        lookahead_qos = QoSProfile(
            reliability=QoSReliabilityPolicy.BEST_EFFORT,
            history=QoSHistoryPolicy.KEEP_LAST,
            depth=1,
        )
        role_qos = QoSProfile(
            reliability=QoSReliabilityPolicy.RELIABLE,
            durability=QoSDurabilityPolicy.TRANSIENT_LOCAL,
            history=QoSHistoryPolicy.KEEP_LAST,
            depth=1,
        )

        self.path_sub = self.create_subscription(
            WaypointPath, '/follower/path', self._on_path, path_qos
        )
        self.pose_sub = self.create_subscription(
            PoseWithCovarianceStamped, 'amcl_pose', self._on_pose, pose_qos
        )
        self.role_sub = self.create_subscription(
            PairRole, '/pair/role', self._on_pair_role, role_qos
        )
        self.cmd_pub = self.create_publisher(Twist, 'cmd_vel', cmd_qos)
        self.status_pub = self.create_publisher(FollowerStatus, '/follower/status', status_qos)
        self.lookahead_pub = self.create_publisher(PointStamped, '/follower/lookahead', lookahead_qos)
        self.leader_pose_pub = self.create_publisher(
            PoseWithCovarianceStamped, '/pair/leader_pose', pose_qos
        )
        self.leader_cmd_vel_pub = self.create_publisher(Twist, '/pair/leader_cmd_vel', cmd_qos)
        self.rotation_pub = self.create_publisher(PairRotation, '/pair/rotation', cmd_qos)

        # Task 300: /pair/wheelbase 구독 → pair_axis_distance 동적 갱신 (D/2)
        wheelbase_qos = QoSProfile(
            reliability=QoSReliabilityPolicy.RELIABLE,
            durability=QoSDurabilityPolicy.TRANSIENT_LOCAL,
            history=QoSHistoryPolicy.KEEP_LAST,
            depth=1,
        )
        self.create_subscription(
            Float32, '/pair/wheelbase',
            self._on_wheelbase, wheelbase_qos,
        )

        self.timer = self.create_timer(1.0 / self.control_frequency, self._control_loop)

        self.get_logger().info(
            f'apro_waypoint_follower started '
            f'(robot_id={self.robot_id}, Ld={self.lookahead_distance:.2f}m, '
            f'vx={self.target_linear_velocity:.2f}m/s, freq={self.control_frequency:.1f}Hz)'
        )

    def _on_wheelbase(self, msg: Float32):
        # Task 300: 두 로봇 사이 측정 거리 D → 페어 중점 = leader 뒤 D/2.
        # apro_pair_follower(follower 측)가 정렬 직후 1회 측정·발행. leader 도 동기화.
        half = float(msg.data) / 2.0
        if abs(self.pair_axis_distance - half) < 1e-3:
            return
        prev = self.pair_axis_distance
        self.pair_axis_distance = half
        self.get_logger().info(
            f'/pair/wheelbase received: D={msg.data:.3f}m '
            f'(pair_axis_distance {prev:.3f} → {half:.3f})'
        )

    def _on_pair_role(self, msg: PairRole):
        new_is_leader = (msg.leader_id == self.robot_id)
        if new_is_leader != self.is_leader:
            role = 'leader' if new_is_leader else 'follower'
            self.get_logger().info(
                f'Pair role updated: robot_id={self.robot_id} -> {role} '
                f'(pair_id={msg.pair_id}, leader_id={msg.leader_id})'
            )
        self.is_leader = new_is_leader

    def _on_path(self, msg: WaypointPath):
        if not msg.waypoints:
            self.get_logger().warn('Received empty WaypointPath, ignoring')
            return
        if not self.is_leader:
            self.get_logger().warn(
                f'Ignoring path (robot_id={self.robot_id} is not leader): '
                f'order_id={msg.order_id}'
            )
            return
        self.current_path = msg
        self.current_index = 0
        self.last_cross_track_error = 0.0
        self.reverse_mode = msg.reverse
        self.state = FollowerStatus.STATE_FOLLOWING
        self.get_logger().info(
            f'New path: order_id={msg.order_id}, {len(msg.waypoints)} waypoints, '
            f'reverse={msg.reverse}'
        )

    def _on_pose(self, msg: PoseWithCovarianceStamped):
        x = msg.pose.pose.position.x
        y = msg.pose.pose.position.y
        q = msg.pose.pose.orientation
        self.last_pose = (x, y, quaternion_to_yaw(q.x, q.y, q.z, q.w))
        if self.is_leader:
            self.leader_pose_pub.publish(msg)

    def _control_loop(self):
        if not self.is_leader:
            return

        if self.state != FollowerStatus.STATE_FOLLOWING:
            self._publish_cmd(0.0, 0.0)
            self._publish_status('')
            return

        if self.last_pose is None:
            self._publish_cmd(0.0, 0.0)
            self._publish_status('waiting for amcl_pose')
            return

        wp = self.current_path.waypoints[self.current_index]

        if wp.action == Waypoint.ACTION_STOP:
            self._publish_cmd(0.0, 0.0)
            self._terminate(FollowerStatus.STATE_ARRIVED, 'STOP action')
            return

        if wp.action == Waypoint.ACTION_ROTATE:
            self._handle_rotate(wp)
            return

        rx, ry, ryaw = self.last_pose
        waypoints_xy = [(w.pose.position.x, w.pose.position.y)
                        for w in self.current_path.waypoints]

        # ADR-0019 v3: path 추종 주체 = 페어 중점 (waypoints는 페어 중점 좌표)
        pair_center = (
            rx - self.pair_axis_distance * math.cos(ryaw),
            ry - self.pair_axis_distance * math.sin(ryaw),
        )

        cte = path_cross_track_error(pair_center, waypoints_xy)
        self.last_cross_track_error = cte

        if cte > self.cross_track_error_threshold:
            self._publish_cmd(0.0, 0.0)
            self._terminate(
                FollowerStatus.STATE_STOPPED_DEVIATION,
                f'cross-track error {cte:.3f}m exceeds {self.cross_track_error_threshold:.2f}m',
            )
            return

        if (self.current_index >= len(waypoints_xy) - 2
                and euclidean_distance(pair_center, waypoints_xy[-1]) <= self.goal_tolerance):
            self._publish_cmd(0.0, 0.0)
            self._terminate(FollowerStatus.STATE_ARRIVED, 'Reached goal')
            return

        if (euclidean_distance(pair_center, waypoints_xy[self.current_index])
                <= self.waypoint_tolerance
                and self.current_index < len(waypoints_xy) - 1):
            self.current_index += 1

        lookahead = find_lookahead_point_on_path(pair_center, waypoints_xy, self.lookahead_distance)
        if lookahead is None:
            self._publish_cmd(0.0, 0.0)
            return

        vx = -self.target_linear_velocity if self.reverse_mode else self.target_linear_velocity
        omega = compute_angular_velocity(
            pair_center, ryaw, lookahead, vx, self.lookahead_distance
        )
        omega = max(-self.max_angular_velocity, min(self.max_angular_velocity, omega))

        # pair_center body-frame lateral = vy - h*omega (h = pair_axis_distance).
        # vy=0 일 때 omega 가 pair_center 를 옆으로 끌어 직선 path 에서 cte 발산.
        # vy = h*omega 로 상쇄 → pair_center 가 unicycle 가정 부합 (메카넘 활용).
        vy = self.pair_axis_distance * omega
        self._publish_cmd(vx, omega, vy)
        self._publish_status('')
        self._publish_lookahead(lookahead)

    def _handle_rotate(self, wp: Waypoint):
        rx, ry, ryaw = self.last_pose
        target_yaw = quaternion_to_yaw(
            wp.pose.orientation.x, wp.pose.orientation.y,
            wp.pose.orientation.z, wp.pose.orientation.w,
        )
        rotation_center = (wp.pose.position.x, wp.pose.position.y)

        vx, vy, omega, done = compute_pair_rotation_cmd(
            (rx, ry, ryaw), rotation_center, target_yaw,
            self.rotation_omega, self.rotation_yaw_tolerance,
        )
        omega = max(-self.max_angular_velocity, min(self.max_angular_velocity, omega))

        self._publish_cmd(vx, omega, vy)
        self._publish_pair_rotation(rotation_center, omega, active=not done)

        if done:
            if self.current_index < len(self.current_path.waypoints) - 1:
                self.current_index += 1
                self.get_logger().info(
                    f'Rotation complete (yaw={math.degrees(ryaw):.1f}°), '
                    f'advancing to waypoint {self.current_index}'
                )
            else:
                self._publish_cmd(0.0, 0.0)
                self._terminate(
                    FollowerStatus.STATE_ARRIVED,
                    'Rotation complete + path end',
                )
        else:
            self._publish_status(
                f'rotating: {math.degrees(ryaw):.1f}° -> {math.degrees(target_yaw):.1f}°'
            )

    def _publish_cmd(self, vx, omega, vy=0.0):
        msg = Twist()
        msg.linear.x = float(vx)
        msg.linear.y = float(vy)
        msg.angular.z = float(omega)
        self.cmd_pub.publish(msg)
        if self.is_leader:
            self.leader_cmd_vel_pub.publish(msg)

    def _publish_pair_rotation(self, center, omega, active):
        msg = PairRotation()
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.header.frame_id = self.map_frame
        msg.center_x = float(center[0])
        msg.center_y = float(center[1])
        msg.omega = float(omega)
        msg.active = bool(active)
        self.rotation_pub.publish(msg)

    def _publish_status(self, message):
        msg = FollowerStatus()
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.header.frame_id = self.map_frame
        msg.order_id = self.current_path.order_id if self.current_path else ''
        msg.current_index = self.current_index
        msg.cross_track_error = self.last_cross_track_error
        msg.state = self.state
        msg.message = message
        self.status_pub.publish(msg)

    def _publish_lookahead(self, point_xy):
        msg = PointStamped()
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.header.frame_id = self.map_frame
        msg.point.x = float(point_xy[0])
        msg.point.y = float(point_xy[1])
        msg.point.z = 0.0
        self.lookahead_pub.publish(msg)

    def _terminate(self, terminal_state, reason):
        prev = self.state
        self.state = terminal_state
        self.get_logger().info(f'State: {prev} -> {terminal_state} ({reason})')
        self._publish_status(reason)
        self.state = FollowerStatus.STATE_IDLE
        self.current_path = None
        self.current_index = 0


def main(args=None):
    rclpy.init(args=args)
    node = WaypointFollower()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
