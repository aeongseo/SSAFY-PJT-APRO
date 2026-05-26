"""Xbox 360 (xpad) joystick teleop — /joy → /cmd_vel + /lift_cmd (SLAM mapping 용).

매핑 (Xbox 360 / xpad 표준):
  Left stick Y (axes[1])  → linear.x   (전진/후진)
  Left stick X (axes[0])  → linear.y   (좌우 메카넘 횡이동)
  LB (buttons[4]) held + Left stick X → angular.z (제자리 턴), linear는 0
  A  (buttons[0]) rising edge → /lift_cmd: True   (lift)
  B  (buttons[1]) rising edge → /lift_cmd: False  (lower)

cmd_vel은 timer 20Hz publish — joy callback이 늦어도 마지막 명령 유지.
joy_node 자체가 죽으면 마지막 명령 잔류하므로, 안전상 joy_node도 함께 띄울 것.
bridge가 200ms timeout으로 zero 송신 fallback 처리.
"""
import rclpy
from geometry_msgs.msg import Twist
from rclpy.node import Node
from sensor_msgs.msg import Joy
from std_msgs.msg import Bool


# Xbox 360 (xpad) 표준 매핑
AXIS_LX = 0
AXIS_LY = 1
BTN_A = 0
BTN_B = 1
BTN_LB = 4


class JoyTeleopNode(Node):

    def __init__(self):
        super().__init__('joy_teleop_node')

        self.declare_parameter('max_linear_vx', 0.3)
        self.declare_parameter('max_linear_vy', 0.3)
        self.declare_parameter('max_angular_z', 1.0)
        self.declare_parameter('deadzone', 0.1)
        self.declare_parameter('min_linear_speed', 0.2)
        self.declare_parameter('min_angular_speed', 0.5)
        self.declare_parameter('publish_hz', 20.0)

        self.max_vx = float(self.get_parameter('max_linear_vx').value)
        self.max_vy = float(self.get_parameter('max_linear_vy').value)
        self.max_wz = float(self.get_parameter('max_angular_z').value)
        self.deadzone = float(self.get_parameter('deadzone').value)
        self.min_v = float(self.get_parameter('min_linear_speed').value)
        self.min_w = float(self.get_parameter('min_angular_speed').value)
        publish_hz = float(self.get_parameter('publish_hz').value)

        self._cmd = Twist()
        self._prev_a = 0
        self._prev_b = 0

        self.create_subscription(Joy, '/joy', self._on_joy, 10)
        self.pub_cmd = self.create_publisher(Twist, '/cmd_vel', 10)
        self.pub_lift = self.create_publisher(Bool, '/lift_cmd', 10)

        self.timer = self.create_timer(1.0 / publish_hz, self._tick)

        self.get_logger().info(
            f'JoyTeleop ready (Xbox360/xpad): '
            f'max_vx={self.max_vx} max_vy={self.max_vy} max_wz={self.max_wz} '
            f'deadzone={self.deadzone} min_v={self.min_v} min_w={self.min_w}'
        )

    def _apply_deadzone(self, raw: float) -> float:
        if abs(raw) < self.deadzone:
            return 0.0
        sign = 1.0 if raw > 0 else -1.0
        return sign * (abs(raw) - self.deadzone) / (1.0 - self.deadzone)

    def _apply_min(self, v: float, min_v: float) -> float:
        if v == 0.0:
            return 0.0
        sign = 1.0 if v > 0 else -1.0
        return sign * max(abs(v), min_v)

    def _on_joy(self, msg: Joy):
        lx = msg.axes[AXIS_LX] if len(msg.axes) > AXIS_LX else 0.0
        ly = msg.axes[AXIS_LY] if len(msg.axes) > AXIS_LY else 0.0
        lb = msg.buttons[BTN_LB] if len(msg.buttons) > BTN_LB else 0
        a = msg.buttons[BTN_A] if len(msg.buttons) > BTN_A else 0
        b = msg.buttons[BTN_B] if len(msg.buttons) > BTN_B else 0

        lx_dz = self._apply_deadzone(lx)
        ly_dz = self._apply_deadzone(ly)

        if lb:
            self._cmd.linear.x = 0.0
            self._cmd.linear.y = 0.0
            wz = lx_dz * self.max_wz
            self._cmd.angular.z = self._apply_min(wz, self.min_w)
        else:
            vx = ly_dz * self.max_vx
            vy = lx_dz * self.max_vy
            self._cmd.linear.x = self._apply_min(vx, self.min_v)
            self._cmd.linear.y = self._apply_min(vy, self.min_v)
            self._cmd.angular.z = 0.0

        if a and not self._prev_a:
            self.pub_lift.publish(Bool(data=True))
            self.get_logger().info('A → /lift_cmd=True (lift)')
        if b and not self._prev_b:
            self.pub_lift.publish(Bool(data=False))
            self.get_logger().info('B → /lift_cmd=False (lower)')
        self._prev_a = a
        self._prev_b = b

    def _tick(self):
        self.pub_cmd.publish(self._cmd)


def main(args=None):
    rclpy.init(args=args)
    node = JoyTeleopNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
