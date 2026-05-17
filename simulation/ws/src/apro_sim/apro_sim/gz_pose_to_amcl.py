"""Gazebo odometry → ROS2 amcl_pose 변환 노드 (Task 4).

실로봇에서는 AprilTag 카메라 + apro_localization 패키지가 amcl_pose 를 발행하지만,
시뮬에서는 Gazebo 의 ground-truth odometry 를 그대로 amcl_pose 로 변환해 발행한다.

흐름:
  Gazebo OdometryPublisher (또는 MecanumDrive) → /odom (nav_msgs/Odometry)
    → 이 노드 → /amcl_pose (geometry_msgs/PoseWithCovarianceStamped)
    → apro_waypoint_follower 가 자기 위치로 사용

설계 결정:
  - frame_id: 시뮬 단순화로 odom = map 가정 (별도 map → odom transform 안 함)
    waypoint_follower 의 map_frame 파라미터가 'odom' 또는 'map' 둘 다 OK가 되도록
    출력 frame 을 launch 인자로 지정.
  - covariance: 모두 0 (ground truth)
  - 발행 주기: 입력 odom 받을 때마다 즉시 변환 발행 (보통 30Hz)
"""
import rclpy
from rclpy.node import Node
from rclpy.qos import (
    QoSDurabilityPolicy,
    QoSHistoryPolicy,
    QoSProfile,
    QoSReliabilityPolicy,
)

from geometry_msgs.msg import PoseWithCovarianceStamped
from nav_msgs.msg import Odometry


class GzPoseToAmcl(Node):

    def __init__(self):
        super().__init__('gz_pose_to_amcl')

        self.declare_parameter('robot_id', 'robot1')
        self.declare_parameter('output_frame', 'map')
        self.declare_parameter('input_topic', 'odom')
        self.declare_parameter('output_topic', 'amcl_pose')

        self.robot_id = self.get_parameter('robot_id').value
        self.output_frame = self.get_parameter('output_frame').value
        input_topic = self.get_parameter('input_topic').value
        output_topic = self.get_parameter('output_topic').value

        # follower 가 기대하는 QoS (RELIABLE, depth=10) 와 맞춤
        pose_qos = QoSProfile(
            reliability=QoSReliabilityPolicy.RELIABLE,
            history=QoSHistoryPolicy.KEEP_LAST,
            depth=10,
        )

        self.pose_pub = self.create_publisher(
            PoseWithCovarianceStamped, output_topic, pose_qos,
        )
        self.odom_sub = self.create_subscription(
            Odometry, input_topic, self._on_odom, 30,
        )

        self.get_logger().info(
            f'[{self.robot_id}] gz_pose_to_amcl ready '
            f'(sub: {input_topic}, pub: {output_topic}, frame: {self.output_frame})'
        )

    def _on_odom(self, msg: Odometry):
        out = PoseWithCovarianceStamped()
        out.header.stamp = msg.header.stamp
        out.header.frame_id = self.output_frame
        out.pose.pose = msg.pose.pose
        # ground truth — 공분산 0
        out.pose.covariance = [0.0] * 36
        self.pose_pub.publish(out)


def main(args=None):
    rclpy.init(args=args)
    node = GzPoseToAmcl()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
