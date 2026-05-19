"""APRO wheel odometry — 4륜 ω(rad/s) → /odom + odom→base_link TF (ADR-0021 §6).

메카넘 forward kinematics (FL, FR, RL, RR 순서):
    vx  = (w_fl + w_fr + w_rl + w_rr) * r / 4
    vy  = (-w_fl + w_fr + w_rl - w_rr) * r / 4
    wz  = (-w_fl + w_fr - w_rl + w_rr) * r / (4 * (L/2 + W/2))

휠 회전 방향 부호는 실 통합 시 캘리브레이션 (한 바퀴씩 양 ω 입력 → 본체 motion 확인).
"""
import math

import rclpy
from geometry_msgs.msg import Quaternion, TransformStamped
from nav_msgs.msg import Odometry
from rclpy.node import Node
from std_msgs.msg import Float32MultiArray
from tf2_ros import TransformBroadcaster


def _yaw_to_quaternion(yaw: float) -> Quaternion:
    q = Quaternion()
    q.z = math.sin(yaw / 2.0)
    q.w = math.cos(yaw / 2.0)
    return q


class WheelOdomNode(Node):

    def __init__(self):
        super().__init__('wheel_odom_node')

        self.declare_parameter('wheel_radius', 0.04)
        self.declare_parameter('wheel_base', 0.24)
        self.declare_parameter('track_width', 0.20)
        self.declare_parameter('base_frame', 'base_link')
        self.declare_parameter('odom_frame', 'odom')
        self.declare_parameter('publish_tf', True)

        self.r = float(self.get_parameter('wheel_radius').value)
        L = float(self.get_parameter('wheel_base').value)
        W = float(self.get_parameter('track_width').value)
        self.lxy = (L + W) / 2.0   # = L/2 + W/2, 메카넘 ωz 계수
        self.base_frame = self.get_parameter('base_frame').value
        self.odom_frame = self.get_parameter('odom_frame').value
        self.publish_tf = bool(self.get_parameter('publish_tf').value)

        self.x = 0.0
        self.y = 0.0
        self.theta = 0.0
        self.last_stamp = None

        # 상대 토픽 (leading '/' 없음): __ns:= 리매핑 적용을 받기 위함
        self.create_subscription(
            Float32MultiArray, 'wheel_omega', self._on_wheel_omega, 10
        )
        self.pub_odom = self.create_publisher(Odometry, 'odom', 10)
        self.tf_broadcaster = (
            TransformBroadcaster(self) if self.publish_tf else None
        )

        self.get_logger().info(
            f'wheel_odom_node started: r={self.r:.3f}m, '
            f'(L/2+W/2)={self.lxy:.3f}m, publish_tf={self.publish_tf}'
        )

    def _on_wheel_omega(self, msg: Float32MultiArray):
        if len(msg.data) != 4:
            self.get_logger().warn(
                f'/wheel_omega expects len=4, got {len(msg.data)}'
            )
            return
        w_fl, w_fr, w_rl, w_rr = msg.data

        vx = (w_fl + w_fr + w_rl + w_rr) * self.r / 4.0
        vy = (-w_fl + w_fr + w_rl - w_rr) * self.r / 4.0
        wz = (-w_fl + w_fr - w_rl + w_rr) * self.r / (4.0 * self.lxy)

        now = self.get_clock().now()
        if self.last_stamp is None:
            self.last_stamp = now
            return
        dt = (now - self.last_stamp).nanoseconds * 1e-9
        self.last_stamp = now
        if dt <= 0.0 or dt > 1.0:
            return

        cos_t = math.cos(self.theta)
        sin_t = math.sin(self.theta)
        self.x += (vx * cos_t - vy * sin_t) * dt
        self.y += (vx * sin_t + vy * cos_t) * dt
        new_theta = self.theta + wz * dt
        self.theta = math.atan2(math.sin(new_theta), math.cos(new_theta))

        stamp = now.to_msg()
        quat = _yaw_to_quaternion(self.theta)

        odom = Odometry()
        odom.header.stamp = stamp
        odom.header.frame_id = self.odom_frame
        odom.child_frame_id = self.base_frame
        odom.pose.pose.position.x = self.x
        odom.pose.pose.position.y = self.y
        odom.pose.pose.orientation = quat
        odom.twist.twist.linear.x = vx
        odom.twist.twist.linear.y = vy
        odom.twist.twist.angular.z = wz
        self.pub_odom.publish(odom)

        if self.tf_broadcaster is not None:
            t = TransformStamped()
            t.header.stamp = stamp
            t.header.frame_id = self.odom_frame
            t.child_frame_id = self.base_frame
            t.transform.translation.x = self.x
            t.transform.translation.y = self.y
            t.transform.rotation = quat
            self.tf_broadcaster.sendTransform(t)


def main(args=None):
    rclpy.init(args=args)
    node = WheelOdomNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
