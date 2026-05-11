import math

import rclpy
from rclpy.node import Node
from rclpy.qos import (
    QoSDurabilityPolicy,
    QoSHistoryPolicy,
    QoSProfile,
    QoSReliabilityPolicy,
)

from apro_interfaces.msg import PairRole, Waypoint, WaypointPath


# 격자 (페어 중점) 좌표
# 행: A=4, B=3, C=2, D=1, E=0
# 열: 1, 2, 3, 4, 5
E5 = (5.0, 0.0)
E4 = (4.0, 0.0)
D4 = (4.0, 1.0)
C4 = (4.0, 2.0)
C3 = (3.0, 2.0)
C2 = (2.0, 2.0)
B2 = (2.0, 3.0)

# ADR-0019 v3: 모든 path waypoints는 페어 중점 도달 좌표 (격자 그대로)

# Path 1: E5 → E4 reverse (-X). 본체 yaw=0
WAYPOINTS_REVERSE_E5_E4 = [
    (E5[0], E5[1], 'move', 0.0),
    (E4[0], E4[1], 'move', 0.0),
]

# Path 2: E4 ROTATE 90° + E4 → D4 → C4 forward (+Y). yaw 0 → π/2
WAYPOINTS_ROTATE_E4_TO_C4 = [
    (E4[0], E4[1], 'rotate', math.pi / 2),
    (D4[0], D4[1], 'move', math.pi / 2),
    (C4[0], C4[1], 'move', math.pi / 2),
]

# Path 3: C4 ROTATE 90° + C4 → C3 → C2 forward (-X). yaw π/2 → π
WAYPOINTS_ROTATE_C4_TO_C2 = [
    (C4[0], C4[1], 'rotate', math.pi),
    (C3[0], C3[1], 'move', math.pi),
    (C2[0], C2[1], 'move', math.pi),
]

# Path 4: C2 ROTATE -90° + C2 → B2 forward (+Y). yaw π → π/2
WAYPOINTS_ROTATE_C2_TO_B2 = [
    (C2[0], C2[1], 'rotate', math.pi / 2),
    (B2[0], B2[1], 'move', math.pi / 2),
]


class PathPublisher(Node):

    def __init__(self):
        super().__init__('path_publisher')

        self.declare_parameter('reverse_e5_e4_delay_sec', 1.0)
        self.declare_parameter('rotate_e4_to_c4_delay_sec', 8.0)
        self.declare_parameter('rotate_c4_to_c2_delay_sec', 24.0)
        self.declare_parameter('rotate_c2_to_b2_delay_sec', 40.0)
        self.declare_parameter('frame_id', 'map')
        self.declare_parameter('leader_id', 'robot1')
        self.declare_parameter('follower_id', 'robot2')
        self.declare_parameter('pair_id', 'pair_AB')

        delay_1 = self.get_parameter('reverse_e5_e4_delay_sec').value
        delay_2 = self.get_parameter('rotate_e4_to_c4_delay_sec').value
        delay_3 = self.get_parameter('rotate_c4_to_c2_delay_sec').value
        delay_4 = self.get_parameter('rotate_c2_to_b2_delay_sec').value
        self.frame_id = self.get_parameter('frame_id').value
        self.leader_id = self.get_parameter('leader_id').value
        self.follower_id = self.get_parameter('follower_id').value
        self.pair_id = self.get_parameter('pair_id').value

        path_qos = QoSProfile(
            reliability=QoSReliabilityPolicy.RELIABLE,
            durability=QoSDurabilityPolicy.TRANSIENT_LOCAL,
            history=QoSHistoryPolicy.KEEP_LAST,
            depth=1,
        )
        self.path_pub = self.create_publisher(WaypointPath, '/follower/path', path_qos)
        self.role_pub = self.create_publisher(PairRole, '/pair/role', path_qos)

        self.timer_1 = self.create_timer(delay_1, self._publish_reverse_e5_e4)
        self.timer_2 = self.create_timer(delay_2, self._publish_rotate_e4_to_c4)
        self.timer_3 = self.create_timer(delay_3, self._publish_rotate_c4_to_c2)
        self.timer_4 = self.create_timer(delay_4, self._publish_rotate_c2_to_b2)

        self.get_logger().info(
            f'path_publisher started: '
            f'reverse_E5_E4 in {delay_1:.1f}s, '
            f'rotate_E4_to_C4 in {delay_2:.1f}s, '
            f'rotate_C4_to_C2 in {delay_3:.1f}s, '
            f'rotate_C2_to_B2 in {delay_4:.1f}s'
        )

    def _publish_reverse_e5_e4(self):
        self._publish_path(WAYPOINTS_REVERSE_E5_E4, 'mission_E5_E4_reverse', reverse=True)
        self.timer_1.cancel()

    def _publish_rotate_e4_to_c4(self):
        self._publish_path(WAYPOINTS_ROTATE_E4_TO_C4, 'mission_E4_to_C4', reverse=False)
        self.timer_2.cancel()

    def _publish_rotate_c4_to_c2(self):
        self._publish_path(WAYPOINTS_ROTATE_C4_TO_C2, 'mission_C4_to_C2', reverse=False)
        self.timer_3.cancel()

    def _publish_rotate_c2_to_b2(self):
        self._publish_path(WAYPOINTS_ROTATE_C2_TO_B2, 'mission_C2_to_B2', reverse=False)
        self.timer_4.cancel()

    def _publish_path(self, waypoints, order_id, reverse):
        msg = WaypointPath()
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.header.frame_id = self.frame_id
        msg.order_id = order_id
        msg.reverse = reverse

        for x, y, action_str, yaw in waypoints:
            wp = Waypoint()
            wp.pose.position.x = float(x)
            wp.pose.position.y = float(y)
            wp.pose.position.z = 0.0
            wp.pose.orientation.z = math.sin(yaw / 2.0)
            wp.pose.orientation.w = math.cos(yaw / 2.0)
            if action_str == 'rotate':
                wp.action = Waypoint.ACTION_ROTATE
            elif action_str == 'stop':
                wp.action = Waypoint.ACTION_STOP
            else:
                wp.action = Waypoint.ACTION_MOVE
            wp.node_id = ''
            msg.waypoints.append(wp)

        self.path_pub.publish(msg)

        role = PairRole()
        role.header.stamp = self.get_clock().now().to_msg()
        role.header.frame_id = self.frame_id
        role.pair_id = self.pair_id
        role.leader_id = self.leader_id
        role.follower_id = self.follower_id
        self.role_pub.publish(role)

        self.get_logger().info(
            f'Published path: order_id={order_id}, '
            f'{len(waypoints)} waypoints, reverse={reverse}, leader={self.leader_id}'
        )


def main(args=None):
    rclpy.init(args=args)
    node = PathPublisher()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
