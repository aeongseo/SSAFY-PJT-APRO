import math

import rclpy
from rclpy.node import Node
from rclpy.qos import QoSHistoryPolicy, QoSProfile, QoSReliabilityPolicy

from geometry_msgs.msg import PoseWithCovarianceStamped, TransformStamped, Twist
from tf2_ros import TransformBroadcaster
from visualization_msgs.msg import Marker


class FakePosePublisher(Node):

    def __init__(self):
        super().__init__('fake_pose_publisher')

        self.declare_parameter('init_x', 0.0)
        self.declare_parameter('init_y', 0.0)
        self.declare_parameter('init_yaw', 0.0)
        self.declare_parameter('publish_frequency', 20.0)
        self.declare_parameter('frame_id', 'map')
        self.declare_parameter('base_frame', 'base_link')
        self.declare_parameter('robot_length', 0.32)
        self.declare_parameter('robot_width', 0.28)
        self.declare_parameter('body_color_r', 0.2)
        self.declare_parameter('body_color_g', 0.6)
        self.declare_parameter('body_color_b', 1.0)

        self.x = self.get_parameter('init_x').value
        self.y = self.get_parameter('init_y').value
        self.yaw = self.get_parameter('init_yaw').value
        freq = self.get_parameter('publish_frequency').value
        self.frame_id = self.get_parameter('frame_id').value
        self.base_frame = self.get_parameter('base_frame').value
        self.robot_length = self.get_parameter('robot_length').value
        self.robot_width = self.get_parameter('robot_width').value
        self.body_color_r = self.get_parameter('body_color_r').value
        self.body_color_g = self.get_parameter('body_color_g').value
        self.body_color_b = self.get_parameter('body_color_b').value
        self.dt = 1.0 / freq

        self.vx = 0.0
        self.vy = 0.0
        self.omega = 0.0

        cmd_qos = QoSProfile(
            reliability=QoSReliabilityPolicy.RELIABLE,
            history=QoSHistoryPolicy.KEEP_LAST,
            depth=1,
        )
        pose_qos = QoSProfile(
            reliability=QoSReliabilityPolicy.RELIABLE,
            history=QoSHistoryPolicy.KEEP_LAST,
            depth=10,
        )
        marker_qos = QoSProfile(
            reliability=QoSReliabilityPolicy.RELIABLE,
            history=QoSHistoryPolicy.KEEP_LAST,
            depth=1,
        )

        self.cmd_sub = self.create_subscription(Twist, 'cmd_vel', self._on_cmd, cmd_qos)
        self.pose_pub = self.create_publisher(PoseWithCovarianceStamped, 'amcl_pose', pose_qos)
        self.body_marker_pub = self.create_publisher(Marker, 'robot_body', marker_qos)
        self.tf_broadcaster = TransformBroadcaster(self)

        self.timer = self.create_timer(self.dt, self._tick)

        self.get_logger().info(
            f'fake_pose_publisher started '
            f'(init=({self.x:.2f}, {self.y:.2f}, {self.yaw:.2f}), '
            f'base_frame={self.base_frame}, freq={freq:.1f}Hz)'
        )

    def _on_cmd(self, msg: Twist):
        self.vx = msg.linear.x
        self.vy = msg.linear.y
        self.omega = msg.angular.z

    def _tick(self):
        self.yaw += self.omega * self.dt
        self.yaw = math.atan2(math.sin(self.yaw), math.cos(self.yaw))
        # Mecanum unicycle (vx forward + vy lateral in body frame)
        self.x += (self.vx * math.cos(self.yaw) - self.vy * math.sin(self.yaw)) * self.dt
        self.y += (self.vx * math.sin(self.yaw) + self.vy * math.cos(self.yaw)) * self.dt

        now = self.get_clock().now().to_msg()
        qz = math.sin(self.yaw / 2.0)
        qw = math.cos(self.yaw / 2.0)

        msg = PoseWithCovarianceStamped()
        msg.header.stamp = now
        msg.header.frame_id = self.frame_id
        msg.pose.pose.position.x = self.x
        msg.pose.pose.position.y = self.y
        msg.pose.pose.position.z = 0.0
        msg.pose.pose.orientation.z = qz
        msg.pose.pose.orientation.w = qw
        self.pose_pub.publish(msg)

        tf = TransformStamped()
        tf.header.stamp = now
        tf.header.frame_id = self.frame_id
        tf.child_frame_id = self.base_frame
        tf.transform.translation.x = self.x
        tf.transform.translation.y = self.y
        tf.transform.translation.z = 0.0
        tf.transform.rotation.z = qz
        tf.transform.rotation.w = qw
        self.tf_broadcaster.sendTransform(tf)

        body = Marker()
        body.header.stamp = now
        body.header.frame_id = self.base_frame
        body.ns = 'robot'
        body.id = 0
        body.type = Marker.CUBE
        body.action = Marker.ADD
        body.scale.x = self.robot_length
        body.scale.y = self.robot_width
        body.scale.z = 0.05
        body.pose.position.z = 0.025
        body.pose.orientation.w = 1.0
        body.color.r = self.body_color_r
        body.color.g = self.body_color_g
        body.color.b = self.body_color_b
        body.color.a = 0.8
        self.body_marker_pub.publish(body)


def main(args=None):
    rclpy.init(args=args)
    node = FakePosePublisher()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
