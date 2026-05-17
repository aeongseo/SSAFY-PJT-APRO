"""그리퍼 prismatic 제어 — Task 5.

`/lift_cmd` (String "lift" / "lower") 받아서 페어 두 로봇의 좌우 그리퍼
prismatic 조인트를 Float64 position command 로 발행.

각 로봇마다 left/right gripper 가 있고 URDF 의 JointPositionController plugin 이
Float64 target position 을 받아 PID 제어.

발행 토픽 (각 로봇):
  /robot1/left_gripper_cmd  (Float64)
  /robot1/right_gripper_cmd (Float64)
  /robot2/left_gripper_cmd  (Float64)
  /robot2/right_gripper_cmd (Float64)

값:
  열림 (open):  0.0  — 그리퍼 팔이 차체 측면 끝
  닫힘 (close): 0.04 — 안쪽으로 4cm 이동 (타이어 잡는 위치)
"""
import rclpy
from rclpy.node import Node

from std_msgs.msg import Float64, String


class GripperControlNode(Node):

    # 그리퍼: revolute swing-out (현대위아 fork-type)
    OPEN_POSITION = 0.0           # stowed: 팔이 차체 길이방향 (+x) 으로 접힘
    CLOSE_POSITION = 1.5707963    # extended: 90도 swing-out, 차체 측면 ±y 외부

    def __init__(self):
        super().__init__('gripper_control_node')

        self.declare_parameter('robots', ['robot1', 'robot2'])
        self.declare_parameter('lift_cmd_topic', '/lift_cmd')
        self.declare_parameter('open_position', self.OPEN_POSITION)
        self.declare_parameter('close_position', self.CLOSE_POSITION)

        self.robots = self.get_parameter('robots').value
        cmd_topic = self.get_parameter('lift_cmd_topic').value
        self.open_pos = self.get_parameter('open_position').value
        self.close_pos = self.get_parameter('close_position').value

        # 각 로봇별 좌/우 그리퍼 발행자
        self.pubs = {}
        for rid in self.robots:
            for side in ('left_gripper', 'right_gripper'):
                self.pubs[(rid, side)] = self.create_publisher(
                    Float64, f'/{rid}/{side}_cmd', 10,
                )

        self.create_subscription(String, cmd_topic, self._on_cmd, 10)

        # 시작 시 열린 상태로 초기화 (1회만 발행, plugin 이 latch 함)
        self.create_timer(1.0, self._init_open_once)
        self._init_done = False

        self.get_logger().info(
            f'gripper_control_node ready (robots={self.robots}, '
            f'open={self.open_pos}, close={self.close_pos})'
        )

    def _init_open_once(self):
        if self._init_done:
            return
        self._publish_all(self.open_pos)
        self._init_done = True
        self.get_logger().info('초기 그리퍼 위치 = OPEN')

    def _on_cmd(self, msg: String):
        cmd = msg.data.strip().lower()
        if cmd in ('lift', 'close', 'attach'):
            self._publish_all(self.close_pos)
            self.get_logger().info('LIFT → 그리퍼 CLOSE')
        elif cmd in ('lower', 'open', 'release', 'detach', 'drop'):
            self._publish_all(self.open_pos)
            self.get_logger().info('LOWER → 그리퍼 OPEN')
        else:
            self.get_logger().warn(f'알 수 없는 lift_cmd: "{cmd}"')

    def _publish_all(self, position):
        m = Float64()
        m.data = float(position)
        for pub in self.pubs.values():
            pub.publish(m)


def main(args=None):
    rclpy.init(args=args)
    node = GripperControlNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
