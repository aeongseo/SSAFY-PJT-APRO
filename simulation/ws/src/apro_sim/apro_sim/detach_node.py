"""차량 detach 트리거 노드 (Task 3).

ROS2 측에서 `lift_cmd` String 토픽을 받으면, Gazebo의 DetachableJoint plugin에
연결된 `detach` 토픽(gz.msgs.Empty)으로 trigger를 발행한다.
ros_gz_bridge가 ROS std_msgs/msg/Empty <-> gz.msgs.Empty 변환을 담당한다.

흐름:
  외부 publisher → /robot1/lift_cmd ("detach")
    → 이 노드가 /robot1/detach (Empty) 발행
    → Gazebo DetachableJoint plugin이 메시지 수신 → joint 해제
    → 차량이 그 자리에 떨어져 남음 (로봇만 자유롭게 이동 가능)

주의:
  - DetachableJoint plugin은 1회성. 한 번 detach 후 재결합 불가.
  - 시연 시나리오: "차량 들고 슬롯으로 운반 → 도착 시 detach → 빠져나옴"
  - 재attach가 필요하면 Gazebo world reset (시연 사이) 또는 별도 plugin 필요.
"""
import rclpy
from rclpy.node import Node
from std_msgs.msg import Empty, String


class DetachNode(Node):

    def __init__(self):
        super().__init__('detach_node')
        self.declare_parameter('robot_id', 'robot1')
        self.robot_id = self.get_parameter('robot_id').value

        self.detached = False

        self.cmd_sub = self.create_subscription(
            String, 'lift_cmd', self._on_cmd, 10,
        )
        self.detach_pub = self.create_publisher(Empty, 'detach', 10)

        self.get_logger().info(
            f'[{self.robot_id}] detach_node ready '
            f'(sub: lift_cmd, pub: detach)'
        )

    def _on_cmd(self, msg: String):
        cmd = msg.data.strip().lower()
        if cmd in ('detach', 'lower', 'release', 'drop'):
            if self.detached:
                self.get_logger().warn(
                    f'[{self.robot_id}] 이미 detach됨 — 재결합 불가 (시뮬 reset 필요)'
                )
                return
            self.detach_pub.publish(Empty())
            self.detached = True
            self.get_logger().info(
                f'[{self.robot_id}] DETACH 발행 — 차량이 현재 위치에 분리됨'
            )
        else:
            self.get_logger().info(
                f'[{self.robot_id}] 알 수 없는 lift_cmd: "{cmd}" '
                f'(지원: detach|lower|release|drop)'
            )


def main(args=None):
    rclpy.init(args=args)
    node = DetachNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
