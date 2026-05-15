"""리프팅 중 LiDAR 좌·우 시야 마스킹 (ADR-0022 §5).

/lift_cmd=True 동안 /scan 좌·우 각도 구간을 inf로 처리하여 /scan_masked 발행.
False 동안에는 raw scan을 그대로 통과.

AMCL launch에서 /scan -> /scan_masked remap하여 리프팅 중에도 측위 보호.
"""
import math

import numpy as np
import rclpy
from rclpy.node import Node
from sensor_msgs.msg import LaserScan
from std_msgs.msg import Bool


class ScanMaskNode(Node):

    def __init__(self):
        super().__init__('scan_mask_node')

        # ADR-0022 §5.2 — 좌·우 90° ± 25° 기본 (시연 환경: 바퀴 차지 36.5° + 안전 마진)
        self.declare_parameter('mask_left_deg_center', 90.0)
        self.declare_parameter('mask_left_deg_halfwidth', 25.0)
        self.declare_parameter('mask_right_deg_center', -90.0)
        self.declare_parameter('mask_right_deg_halfwidth', 25.0)

        ml_c = float(self.get_parameter('mask_left_deg_center').value)
        ml_h = float(self.get_parameter('mask_left_deg_halfwidth').value)
        mr_c = float(self.get_parameter('mask_right_deg_center').value)
        mr_h = float(self.get_parameter('mask_right_deg_halfwidth').value)

        self._mask_left = (
            math.radians(ml_c - ml_h), math.radians(ml_c + ml_h)
        )
        self._mask_right = (
            math.radians(mr_c - mr_h), math.radians(mr_c + mr_h)
        )

        self._lifting = False

        self.create_subscription(LaserScan, '/scan', self._on_scan, 10)
        self.create_subscription(Bool, '/lift_cmd', self._on_lift, 10)
        self.pub = self.create_publisher(LaserScan, '/scan_masked', 10)

        self.get_logger().info(
            f'ScanMask ready (ADR-0022 §5): '
            f'left={ml_c}±{ml_h}°, right={mr_c}±{mr_h}° '
            f'(passthrough until /lift_cmd=True)'
        )

    def _on_lift(self, msg: Bool):
        prev = self._lifting
        self._lifting = bool(msg.data)
        if prev != self._lifting:
            self.get_logger().info(
                f'lifting={self._lifting} — mask '
                f'{"ON" if self._lifting else "OFF (passthrough)"}'
            )

    def _on_scan(self, msg: LaserScan):
        if not self._lifting:
            self.pub.publish(msg)
            return

        n = len(msg.ranges)
        if n == 0:
            self.pub.publish(msg)
            return

        angles = msg.angle_min + np.arange(n) * msg.angle_increment
        # normalize angles to [-pi, pi]
        angles = np.arctan2(np.sin(angles), np.cos(angles))

        ll, lh = self._mask_left
        rl, rh = self._mask_right
        mask = (
            ((angles >= ll) & (angles <= lh))
            | ((angles >= rl) & (angles <= rh))
        )

        ranges = np.asarray(msg.ranges, dtype=np.float32)
        ranges = np.where(mask, np.inf, ranges)

        out = LaserScan()
        out.header = msg.header
        out.angle_min = msg.angle_min
        out.angle_max = msg.angle_max
        out.angle_increment = msg.angle_increment
        out.time_increment = msg.time_increment
        out.scan_time = msg.scan_time
        out.range_min = msg.range_min
        out.range_max = msg.range_max
        out.ranges = ranges.tolist()
        out.intensities = list(msg.intensities) if msg.intensities else []
        self.pub.publish(out)


def main(args=None):
    rclpy.init(args=args)
    node = ScanMaskNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
