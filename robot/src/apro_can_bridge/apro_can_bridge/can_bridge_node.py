"""APRO CAN bridge — ROS2 <-> STM32 NUCLEO-F446RE (ADR-0021).

단일 노드에서 TX/RX 통합:

TX (50Hz timer):
  /cmd_vel  (geometry_msgs/Twist)   -> 0x100 CMD_VELOCITY
  /lift_cmd (std_msgs/Bool)         -> 0x110 CMD_LIFT 2B (양 서보 동시, ADR-0021 §4)
  /estop_cmd (std_msgs/Bool)        -> 0x120 CMD_EMERGENCY (이벤트)

RX (polling, 매 timer 내):
  0x200 FB_WHEEL_OMEGA  -> /wheel_omega (Float32MultiArray, 4륜 rad/s)
  0x210 FB_STATUS       -> /robot_status (UInt8MultiArray) + e-stop transition 로그

모든 payload little-endian (ADR-0021 §4).
"""
import struct
import time

import can
import rclpy
from geometry_msgs.msg import Twist
from rclpy.node import Node
from std_msgs.msg import Bool, Float32MultiArray, UInt8MultiArray


CAN_ID_CMD_VELOCITY = 0x100
CAN_ID_CMD_LIFT = 0x110
CAN_ID_CMD_EMERGENCY = 0x120
CAN_ID_FB_WHEEL_OMEGA = 0x200
CAN_ID_FB_STATUS = 0x210

STATE_RUNNING = 1
STATE_ESTOP = 2


def _clamp(v, lo, hi):
    return max(lo, min(hi, v))


class CanBridgeNode(Node):

    def __init__(self):
        super().__init__('can_bridge_node')

        self.declare_parameter('can_channel', 'can0')
        self.declare_parameter('can_interface', 'socketcan')
        self.declare_parameter('send_hz', 50.0)
        self.declare_parameter('cmd_timeout_s', 0.2)
        self.declare_parameter('max_vx_mm_s', 1340)
        self.declare_parameter('max_wz_mrad_s', 6090)

        self.can_channel = self.get_parameter('can_channel').value
        self.can_interface = self.get_parameter('can_interface').value
        self.send_hz = float(self.get_parameter('send_hz').value)
        self.cmd_timeout_s = float(self.get_parameter('cmd_timeout_s').value)
        self.max_vx_mm_s = int(self.get_parameter('max_vx_mm_s').value)
        self.max_wz_mrad_s = int(self.get_parameter('max_wz_mrad_s').value)

        try:
            self.bus = can.interface.Bus(
                channel=self.can_channel, interface=self.can_interface
            )
        except Exception as e:
            self.get_logger().error(
                f'CAN open failed ({self.can_interface}:{self.can_channel}): '
                f'{type(e).__name__}: {e}'
            )
            raise

        self.get_logger().info(
            f'CAN ready: {self.can_interface}:{self.can_channel} @ 500kbps '
            f'(send {self.send_hz:.0f}Hz, timeout {self.cmd_timeout_s*1000:.0f}ms)'
        )

        # state
        self.last_cmd_vel = (0.0, 0.0, 0.0)
        self.last_cmd_time = 0.0
        self.tx_counter = 0
        self.last_status_state = None

        # ROS2 IO — 상대 토픽 (leading '/' 없음): __ns:= 리매핑 적용을 받기 위함
        self.create_subscription(Twist, 'cmd_vel', self._on_cmd_vel, 10)
        self.create_subscription(Bool, 'lift_cmd', self._on_lift_cmd, 10)
        self.create_subscription(Bool, 'estop_cmd', self._on_estop_cmd, 10)

        self.pub_wheel_omega = self.create_publisher(
            Float32MultiArray, 'wheel_omega', 10
        )
        self.pub_robot_status = self.create_publisher(
            UInt8MultiArray, 'robot_status', 10
        )

        self.timer = self.create_timer(1.0 / self.send_hz, self._on_timer)

    def destroy_node(self):
        try:
            self.bus.shutdown()
        except Exception:
            pass
        super().destroy_node()

    def _on_cmd_vel(self, msg: Twist):
        self.last_cmd_vel = (msg.linear.x, msg.linear.y, msg.angular.z)
        self.last_cmd_time = time.monotonic()

    def _on_lift_cmd(self, msg: Bool):
        # ADR-0021 §4: payload=[servo1_target, servo2_target]
        # 옵션 (i) 단순 동시 — 전/후륜 서보에 같은 값 송신
        val = 1 if msg.data else 0
        payload = bytes([val, val])
        try:
            self.bus.send(can.Message(
                arbitration_id=CAN_ID_CMD_LIFT,
                data=payload, is_extended_id=False,
            ))
            self.get_logger().info(f'TX 0x110 lift=[{val},{val}] (전/후륜 동시)')
        except can.CanError as e:
            self.get_logger().error(f'TX 0x110 failed: {e}')

    def _on_estop_cmd(self, msg: Bool):
        payload = bytes([1 if msg.data else 0])
        try:
            self.bus.send(can.Message(
                arbitration_id=CAN_ID_CMD_EMERGENCY,
                data=payload, is_extended_id=False,
            ))
            self.get_logger().warning(f'TX 0x120 estop={int(msg.data)}')
        except can.CanError as e:
            self.get_logger().error(f'TX 0x120 failed: {e}')

    def _on_timer(self):
        # 1) TX 0x100 — cmd_vel timeout 시 zero 송신
        now = time.monotonic()
        fresh = (self.last_cmd_time > 0.0 and
                 (now - self.last_cmd_time) <= self.cmd_timeout_s)
        if fresh:
            vx_m, vy_m, wz_r = self.last_cmd_vel
        else:
            vx_m = vy_m = wz_r = 0.0

        vx_mm = int(_clamp(round(vx_m * 1000.0),
                           -self.max_vx_mm_s, self.max_vx_mm_s))
        vy_mm = int(_clamp(round(vy_m * 1000.0),
                           -self.max_vx_mm_s, self.max_vx_mm_s))
        wz_mr = int(_clamp(round(wz_r * 1000.0),
                           -self.max_wz_mrad_s, self.max_wz_mrad_s))

        flags = 0x01 if fresh else 0x00
        payload = struct.pack('<hhhBB', vx_mm, vy_mm, wz_mr,
                              flags, self.tx_counter)

        try:
            self.bus.send(can.Message(
                arbitration_id=CAN_ID_CMD_VELOCITY,
                data=payload, is_extended_id=False,
            ))
        except can.CanError as e:
            self.get_logger().error(f'TX 0x100 failed: {e}')
        self.tx_counter = (self.tx_counter + 1) & 0xFF

        # 2) RX polling — 누적된 메시지 모두 처리
        while True:
            msg = self.bus.recv(timeout=0.0)
            if msg is None:
                break
            self._dispatch_rx(msg)

    def _dispatch_rx(self, msg: can.Message):
        if msg.is_extended_id:
            return

        if msg.arbitration_id == CAN_ID_FB_WHEEL_OMEGA and len(msg.data) == 8:
            w_fl, w_fr, w_rl, w_rr = struct.unpack('<hhhh', bytes(msg.data))
            out = Float32MultiArray()
            out.data = [w_fl / 100.0, w_fr / 100.0,
                        w_rl / 100.0, w_rr / 100.0]
            self.pub_wheel_omega.publish(out)
            return

        if msg.arbitration_id == CAN_ID_FB_STATUS and len(msg.data) == 8:
            state, err, lift, batt, fault, counter, _ = struct.unpack(
                '<BBBBHBB', bytes(msg.data)
            )
            out = UInt8MultiArray()
            # fault_bits를 byte 단위로 분해해 멀티어레이로 보냄 (LE 순서 유지)
            out.data = [state, err, lift, batt,
                        fault & 0xFF, (fault >> 8) & 0xFF, counter]
            self.pub_robot_status.publish(out)

            if state != self.last_status_state:
                self.last_status_state = state
                if state == STATE_ESTOP:
                    self.get_logger().warning(
                        'STM32 e-stop ACTIVE — /cmd_vel ignored '
                        'until /estop_cmd:=false sent'
                    )
                elif state == STATE_RUNNING:
                    self.get_logger().info('STM32 running OK')


def main(args=None):
    rclpy.init(args=args)
    node = CanBridgeNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
