import rclpy
from rclpy.node import Node
from rclpy.qos import (
    QoSDurabilityPolicy,
    QoSHistoryPolicy,
    QoSProfile,
    QoSReliabilityPolicy,
)

from geometry_msgs.msg import Point, PointStamped
from visualization_msgs.msg import Marker, MarkerArray

from apro_interfaces.msg import WaypointPath


class PathVisualizer(Node):

    def __init__(self):
        super().__init__('path_visualizer')

        self.declare_parameter('frame_id', 'map')
        self.frame_id = self.get_parameter('frame_id').value

        path_qos = QoSProfile(
            reliability=QoSReliabilityPolicy.RELIABLE,
            durability=QoSDurabilityPolicy.TRANSIENT_LOCAL,
            history=QoSHistoryPolicy.KEEP_LAST,
            depth=1,
        )
        marker_qos = QoSProfile(
            reliability=QoSReliabilityPolicy.RELIABLE,
            durability=QoSDurabilityPolicy.TRANSIENT_LOCAL,
            history=QoSHistoryPolicy.KEEP_LAST,
            depth=1,
        )

        lookahead_qos = QoSProfile(
            reliability=QoSReliabilityPolicy.BEST_EFFORT,
            history=QoSHistoryPolicy.KEEP_LAST,
            depth=1,
        )

        self.sub = self.create_subscription(
            WaypointPath, '/follower/path', self._on_path, path_qos
        )
        self.lookahead_sub = self.create_subscription(
            PointStamped, '/follower/lookahead', self._on_lookahead, lookahead_qos
        )
        self.pub = self.create_publisher(MarkerArray, '/path_markers', marker_qos)
        self.lookahead_marker_pub = self.create_publisher(
            Marker, '/lookahead_marker', marker_qos
        )

        self.get_logger().info('path_visualizer started')

    def _on_path(self, msg: WaypointPath):
        markers = MarkerArray()
        now = self.get_clock().now().to_msg()

        line = Marker()
        line.header.stamp = now
        line.header.frame_id = self.frame_id
        line.ns = 'path'
        line.id = 0
        line.type = Marker.LINE_STRIP
        line.action = Marker.ADD
        line.scale.x = 0.03
        line.color.r = 0.0
        line.color.g = 1.0
        line.color.b = 0.0
        line.color.a = 0.8
        line.pose.orientation.w = 1.0
        for w in msg.waypoints:
            p = Point()
            p.x = float(w.pose.position.x)
            p.y = float(w.pose.position.y)
            p.z = 0.0
            line.points.append(p)
        markers.markers.append(line)

        spheres = Marker()
        spheres.header.stamp = now
        spheres.header.frame_id = self.frame_id
        spheres.ns = 'waypoints'
        spheres.id = 1
        spheres.type = Marker.SPHERE_LIST
        spheres.action = Marker.ADD
        spheres.scale.x = 0.08
        spheres.scale.y = 0.08
        spheres.scale.z = 0.08
        spheres.color.r = 1.0
        spheres.color.g = 1.0
        spheres.color.b = 0.0
        spheres.color.a = 1.0
        spheres.pose.orientation.w = 1.0
        for w in msg.waypoints:
            p = Point()
            p.x = float(w.pose.position.x)
            p.y = float(w.pose.position.y)
            p.z = 0.05
            spheres.points.append(p)
        markers.markers.append(spheres)

        self.pub.publish(markers)
        self.get_logger().info(f'Published markers for {len(msg.waypoints)} waypoints')

    def _on_lookahead(self, msg: PointStamped):
        m = Marker()
        m.header = msg.header
        m.ns = 'lookahead'
        m.id = 0
        m.type = Marker.SPHERE
        m.action = Marker.ADD
        m.scale.x = 0.12
        m.scale.y = 0.12
        m.scale.z = 0.12
        m.pose.position = msg.point
        m.pose.orientation.w = 1.0
        m.color.r = 1.0
        m.color.g = 0.0
        m.color.b = 0.0
        m.color.a = 1.0
        self.lookahead_marker_pub.publish(m)


def main(args=None):
    rclpy.init(args=args)
    node = PathVisualizer()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
