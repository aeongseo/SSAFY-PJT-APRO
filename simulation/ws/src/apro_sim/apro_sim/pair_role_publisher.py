"""PairRole 발행 노드 — Task 5 (LIFT 트리거 기반).

`/lift_cmd` "lift" 받으면 PairRole 발행 (leader=robot1, follower=robot2).
→ robot2 의 apro_pair_follower 가 follower 모드로 전환, leader 추적 시작.

Pre-LIFT 에는 발행 안 함 → 두 로봇 모두 is_leader=True 기본 → 독립 동작.

TRANSIENT_LOCAL QoS — 한 번 발행되면 late-join 노드도 받음.
LOWER 시점에는 PairRole 을 "해제" 하지 않음 (1회성, 시연 종료까지 유지).
"""
import rclpy
from rclpy.node import Node
from rclpy.qos import (
    QoSDurabilityPolicy,
    QoSHistoryPolicy,
    QoSProfile,
    QoSReliabilityPolicy,
)

from apro_interfaces.msg import PairRole
from std_msgs.msg import String


class PairRolePublisher(Node):

    def __init__(self):
        super().__init__('pair_role_publisher')
        self.declare_parameter('pair_id', 'pair1')
        self.declare_parameter('leader_id', 'robot1')
        self.declare_parameter('follower_id', 'robot2')
        self.declare_parameter('topic', '/pair/role')
        self.declare_parameter('lift_cmd_topic', '/lift_cmd')

        self.pair_id = self.get_parameter('pair_id').value
        self.leader_id = self.get_parameter('leader_id').value
        self.follower_id = self.get_parameter('follower_id').value
        topic = self.get_parameter('topic').value
        cmd_topic = self.get_parameter('lift_cmd_topic').value

        self.published = False

        role_qos = QoSProfile(
            reliability=QoSReliabilityPolicy.RELIABLE,
            durability=QoSDurabilityPolicy.TRANSIENT_LOCAL,
            history=QoSHistoryPolicy.KEEP_LAST,
            depth=1,
        )

        self.pub = self.create_publisher(PairRole, topic, role_qos)
        self.create_subscription(String, cmd_topic, self._on_cmd, 10)

        self.get_logger().info(
            f'pair_role_publisher ready '
            f'(대기 중 — /lift_cmd "lift" 받으면 PairRole 발행)'
        )

    def _on_cmd(self, msg: String):
        cmd = msg.data.strip().lower()
        if cmd in ('lift', 'attach', 'raise') and not self.published:
            m = PairRole()
            m.header.stamp = self.get_clock().now().to_msg()
            m.pair_id = self.pair_id
            m.leader_id = self.leader_id
            m.follower_id = self.follower_id
            self.pub.publish(m)
            self.published = True
            self.get_logger().info(
                f'LIFT — PairRole 발행: pair_id={self.pair_id}, '
                f'leader={self.leader_id}, follower={self.follower_id}'
            )


def main(args=None):
    rclpy.init(args=args)
    node = PairRolePublisher()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
