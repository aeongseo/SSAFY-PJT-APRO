"""LiDAR 기반 차량 바퀴 정렬 노드 (ADR-0022 §3, §4 구현).

처리 흐름:
  /lift_align_request (Trigger 서비스) → ALIGNING 진입
  /scan 매 콜백마다 ROI 클리핑 → 좌·우 분리 → DBSCAN → 바퀴 후보 검증
  control_tick (10Hz)에서 오차 (dθ, dy, dx) 계산 → P 제어 cmd_vel publish
  tolerance 도달 시 SUCCESS + /pair/self_align_done=True 발행
  timeout 시 FAILED (alignment_failed errorType은 error_collector 측 처리)

좌표계: base_link (FRD가 아닌 ROS REP-103, x=전방, y=좌측, z=상방)
"""
import math
import time
from enum import Enum
from typing import Optional, Tuple

import numpy as np
import rclpy
from geometry_msgs.msg import Twist
from rclpy.node import Node
from sensor_msgs.msg import LaserScan
from std_msgs.msg import Bool, String
from std_srvs.srv import Trigger

try:
    from sklearn.cluster import DBSCAN
except ImportError:
    DBSCAN = None


class AlignState(Enum):
    IDLE = 'idle'
    ALIGNING = 'aligning'
    SUCCESS = 'success'
    FAILED = 'failed'


class LiftAlignNode(Node):

    def __init__(self):
        super().__init__('lift_align_node')

        # ADR-0022 §3.3 파라미터
        self.declare_parameter('roi_x_min', -0.15)
        self.declare_parameter('roi_x_max', 0.15)
        self.declare_parameter('roi_y_abs_min', 0.20)
        self.declare_parameter('roi_y_abs_max', 0.50)
        self.declare_parameter('dbscan_eps', 0.025)
        self.declare_parameter('dbscan_min_samples', 3)
        self.declare_parameter('arc_len_min', 0.10)
        self.declare_parameter('arc_len_max', 0.25)
        self.declare_parameter('tol_dx', 0.01)
        self.declare_parameter('tol_dy', 0.01)
        self.declare_parameter('tol_dtheta_deg', 2.0)
        self.declare_parameter('timeout_s', 5.0)
        self.declare_parameter('gain_dx', 0.5)
        self.declare_parameter('gain_dy', 0.5)
        self.declare_parameter('gain_dtheta', 1.0)
        self.declare_parameter('cmd_vel_max_linear', 0.05)
        self.declare_parameter('cmd_vel_max_angular', 0.3)
        self.declare_parameter('control_hz', 10.0)

        self.roi_x = (
            float(self.get_parameter('roi_x_min').value),
            float(self.get_parameter('roi_x_max').value),
        )
        self.roi_y_abs = (
            float(self.get_parameter('roi_y_abs_min').value),
            float(self.get_parameter('roi_y_abs_max').value),
        )
        self.eps = float(self.get_parameter('dbscan_eps').value)
        self.min_samples = int(self.get_parameter('dbscan_min_samples').value)
        self.arc_min = float(self.get_parameter('arc_len_min').value)
        self.arc_max = float(self.get_parameter('arc_len_max').value)
        self.tol_dx = float(self.get_parameter('tol_dx').value)
        self.tol_dy = float(self.get_parameter('tol_dy').value)
        self.tol_dtheta = math.radians(
            float(self.get_parameter('tol_dtheta_deg').value)
        )
        self.timeout = float(self.get_parameter('timeout_s').value)
        self.k_dx = float(self.get_parameter('gain_dx').value)
        self.k_dy = float(self.get_parameter('gain_dy').value)
        self.k_dtheta = float(self.get_parameter('gain_dtheta').value)
        self.v_max_lin = float(self.get_parameter('cmd_vel_max_linear').value)
        self.v_max_ang = float(self.get_parameter('cmd_vel_max_angular').value)
        control_hz = float(self.get_parameter('control_hz').value)

        # state
        self._state = AlignState.IDLE
        self._latest_scan: Optional[LaserScan] = None
        self._start_time: Optional[float] = None
        self._peer_done = False
        self._self_done = False

        # ROS IO
        self.create_subscription(LaserScan, '/scan', self._on_scan, 10)
        self.create_subscription(
            Bool, '/pair/peer_align_done', self._on_peer_done, 10
        )
        self.create_service(
            Trigger, '/lift_align_request', self._on_align_request
        )

        self.pub_cmd = self.create_publisher(Twist, '/cmd_vel', 10)
        self.pub_status = self.create_publisher(
            String, '/lift_align_status', 10
        )
        self.pub_self_done = self.create_publisher(
            Bool, '/pair/self_align_done', 10
        )

        self.timer = self.create_timer(1.0 / control_hz, self._control_tick)

        if DBSCAN is None:
            self.get_logger().error(
                'sklearn not available — install python3-sklearn'
            )

        self.get_logger().info(
            f'LiftAlign ready (ADR-0022): ROI x={self.roi_x}, '
            f'|y| in {self.roi_y_abs}, tol=[{self.tol_dx*100:.0f}cm, '
            f'{self.tol_dy*100:.0f}cm, {math.degrees(self.tol_dtheta):.0f}°], '
            f'timeout={self.timeout}s'
        )

    def _publish_status(self, msg: str):
        self.pub_status.publish(String(data=msg))
        self.get_logger().info(f'status: {msg}')

    def _on_align_request(self, request, response):
        if self._state == AlignState.ALIGNING:
            response.success = False
            response.message = 'already aligning'
            return response
        self._state = AlignState.ALIGNING
        self._start_time = time.monotonic()
        self._self_done = False
        self._peer_done = False
        self.pub_self_done.publish(Bool(data=False))
        self._publish_status('ALIGNING start')
        response.success = True
        response.message = 'alignment started'
        return response

    def _on_scan(self, msg: LaserScan):
        self._latest_scan = msg

    def _on_peer_done(self, msg: Bool):
        prev = self._peer_done
        self._peer_done = bool(msg.data)
        if not prev and self._peer_done and self._self_done:
            self._publish_status('PAIR_ALIGNED — both robots aligned')

    def _control_tick(self):
        if self._state != AlignState.ALIGNING:
            return
        if self._latest_scan is None:
            return

        if time.monotonic() - self._start_time > self.timeout:
            self._fail('timeout')
            return

        cL, cR = self._detect_wheels(self._latest_scan)
        if cL is None or cR is None:
            self.pub_cmd.publish(Twist())
            return

        dtheta = (
            math.atan2(cR[1] - cL[1], cR[0] - cL[0]) + math.pi / 2.0
        )
        # normalize to [-pi, pi]
        dtheta = math.atan2(math.sin(dtheta), math.cos(dtheta))
        dy = (cL[1] + cR[1]) / 2.0
        dx = (cL[0] + cR[0]) / 2.0

        aligned = (
            abs(dx) < self.tol_dx
            and abs(dy) < self.tol_dy
            and abs(dtheta) < self.tol_dtheta
        )
        if aligned:
            self.pub_cmd.publish(Twist())
            self._self_done = True
            self.pub_self_done.publish(Bool(data=True))
            self._state = AlignState.SUCCESS
            self._publish_status(
                f'ALIGNED (dx={dx*100:+.1f}cm, dy={dy*100:+.1f}cm, '
                f'dtheta={math.degrees(dtheta):+.1f} deg)'
            )
            return

        # P control — priority dtheta -> dy -> dx
        cmd = Twist()
        if abs(dtheta) > self.tol_dtheta:
            cmd.angular.z = self._clamp(
                self.k_dtheta * dtheta, -self.v_max_ang, self.v_max_ang
            )
        elif abs(dy) > self.tol_dy:
            cmd.linear.y = self._clamp(
                -self.k_dy * dy, -self.v_max_lin, self.v_max_lin
            )
        elif abs(dx) > self.tol_dx:
            cmd.linear.x = self._clamp(
                -self.k_dx * dx, -self.v_max_lin, self.v_max_lin
            )
        self.pub_cmd.publish(cmd)

    def _detect_wheels(
        self, scan: LaserScan
    ) -> Tuple[Optional[Tuple[float, float]], Optional[Tuple[float, float]]]:
        if DBSCAN is None:
            return None, None

        n = len(scan.ranges)
        if n == 0:
            return None, None
        angles = scan.angle_min + np.arange(n) * scan.angle_increment
        ranges = np.asarray(scan.ranges, dtype=np.float32)
        valid = (
            np.isfinite(ranges)
            & (ranges > scan.range_min)
            & (ranges < scan.range_max)
        )
        if not valid.any():
            return None, None

        xs = ranges[valid] * np.cos(angles[valid])
        ys = ranges[valid] * np.sin(angles[valid])

        in_x = (xs >= self.roi_x[0]) & (xs <= self.roi_x[1])
        ay = np.abs(ys)
        in_y = (ay >= self.roi_y_abs[0]) & (ay <= self.roi_y_abs[1])
        mask = in_x & in_y
        if mask.sum() < self.min_samples * 2:
            return None, None
        xs, ys = xs[mask], ys[mask]

        left = ys > 0
        right = ys < 0
        cL = self._cluster_center(xs[left], ys[left])
        cR = self._cluster_center(xs[right], ys[right])
        return cL, cR

    def _cluster_center(
        self, xs: np.ndarray, ys: np.ndarray
    ) -> Optional[Tuple[float, float]]:
        if len(xs) < self.min_samples:
            return None
        pts = np.column_stack([xs, ys])
        labels = DBSCAN(
            eps=self.eps, min_samples=self.min_samples
        ).fit_predict(pts)
        if (labels >= 0).sum() == 0:
            return None
        unique, counts = np.unique(labels[labels >= 0], return_counts=True)
        best_label = unique[counts.argmax()]
        cluster = pts[labels == best_label]
        if len(cluster) >= 2:
            spans = cluster.max(axis=0) - cluster.min(axis=0)
            arc_est = float(np.linalg.norm(spans))
            if not (self.arc_min <= arc_est <= self.arc_max):
                return None
        cx = float(cluster[:, 0].mean())
        cy = float(cluster[:, 1].mean())
        return (cx, cy)

    @staticmethod
    def _clamp(v: float, lo: float, hi: float) -> float:
        if v < lo:
            return lo
        if v > hi:
            return hi
        return v

    def _fail(self, reason: str):
        self._state = AlignState.FAILED
        self.pub_cmd.publish(Twist())
        self._publish_status(f'FAILED: {reason}')


def main(args=None):
    rclpy.init(args=args)
    node = LiftAlignNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
