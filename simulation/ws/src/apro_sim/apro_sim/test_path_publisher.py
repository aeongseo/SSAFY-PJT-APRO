"""테스트용 WaypointPath 발행 — Task 4.

apro_waypoint_follower 는 `/follower/path` 토픽으로 `apro_interfaces/WaypointPath`
를 받아 추종한다. 실로봇/시연에서는 apro_mqtt_bridge 의 order_translator 가
서버 VDA5050 order 를 변환해 발행하지만, Task 4 단독 검증 시에는 이 노드로 직접
테스트 경로를 발행한다.

사용:
  # 1) 시뮬 launch 실행 (spawn_world_with_follower.launch.py)
  # 2) 별도 터미널에서:
  ros2 run apro_sim test_path_publisher
  ros2 run apro_sim test_path_publisher --ros-args -p shape:=square
  ros2 run apro_sim test_path_publisher --ros-args -p shape:=diagonal

지원 shape:
  square    — 1m 정사각형 경로 (전진 + 직각 회전)
  diagonal  — 사선 경로 (메카넘 사선 검증용)
  forward   — 단순 직선 1m
"""
import math

import rclpy
from rclpy.node import Node
from rclpy.qos import (
    QoSDurabilityPolicy,
    QoSHistoryPolicy,
    QoSProfile,
    QoSReliabilityPolicy,
)

from apro_interfaces.msg import Waypoint, WaypointPath


def _yaw_to_quat(yaw):
    """Z축 yaw → 쿼터니언 (x,y,z,w)."""
    return (0.0, 0.0, math.sin(yaw / 2.0), math.cos(yaw / 2.0))


def _wp(node_id, x, y, yaw=0.0, action=Waypoint.ACTION_MOVE):
    wp = Waypoint()
    wp.node_id = node_id
    wp.pose.position.x = float(x)
    wp.pose.position.y = float(y)
    wp.pose.position.z = 0.0
    qx, qy, qz, qw = _yaw_to_quat(yaw)
    wp.pose.orientation.x = qx
    wp.pose.orientation.y = qy
    wp.pose.orientation.z = qz
    wp.pose.orientation.w = qw
    wp.action = action
    return wp


def _build_square_path(start_x, start_y, side=1.0):
    """현재 위치에서 한 변 side 미터 정사각형 경로 (반시계)."""
    return [
        _wp('n0', start_x,          start_y),
        _wp('n1', start_x + side,   start_y),
        _wp('n2', start_x + side,   start_y + side),
        _wp('n3', start_x,          start_y + side),
        _wp('n4', start_x,          start_y, action=Waypoint.ACTION_STOP),
    ]


def _build_diagonal_path(start_x, start_y, length=1.5):
    """사선 경로 — 메카넘 사선 검증용."""
    return [
        _wp('n0', start_x,                          start_y),
        _wp('n1', start_x + length * 0.707,         start_y + length * 0.707),
        _wp('n2', start_x,                          start_y, action=Waypoint.ACTION_STOP),
    ]


def _build_forward_path(start_x, start_y, length=1.0):
    return [
        _wp('n0', start_x,          start_y),
        _wp('n1', start_x + length, start_y, action=Waypoint.ACTION_STOP),
    ]


class TestPathPublisher(Node):

    def __init__(self):
        super().__init__('test_path_publisher')
        self.declare_parameter('shape', 'square')
        self.declare_parameter('start_x', -1.5)
        self.declare_parameter('start_y', 1.0)
        self.declare_parameter('side', 1.0)
        self.declare_parameter('order_id', 'sim-test-01')

        shape = self.get_parameter('shape').value
        sx = self.get_parameter('start_x').value
        sy = self.get_parameter('start_y').value
        side = self.get_parameter('side').value
        order_id = self.get_parameter('order_id').value

        # follower 가 TRANSIENT_LOCAL 로 받는 path QoS 와 매칭 (late-join 대응)
        path_qos = QoSProfile(
            reliability=QoSReliabilityPolicy.RELIABLE,
            durability=QoSDurabilityPolicy.TRANSIENT_LOCAL,
            history=QoSHistoryPolicy.KEEP_LAST,
            depth=1,
        )
        self.pub = self.create_publisher(WaypointPath, '/follower/path', path_qos)

        if shape == 'square':
            wps = _build_square_path(sx, sy, side)
        elif shape == 'diagonal':
            wps = _build_diagonal_path(sx, sy, side)
        elif shape == 'forward':
            wps = _build_forward_path(sx, sy, side)
        else:
            self.get_logger().error(f'알 수 없는 shape: {shape}')
            raise SystemExit(1)

        msg = WaypointPath()
        msg.order_id = order_id
        msg.waypoints = wps
        msg.reverse = False

        # TRANSIENT_LOCAL 이라 한 번만 발행 후 종료해도 follower 는 받을 수 있음
        self.pub.publish(msg)
        self.get_logger().info(
            f'[{shape}] WaypointPath 발행 (order_id={order_id}, {len(wps)} waypoints)'
        )

        # 발행 후 잠시 대기 (메시지 전달 보장)
        self.create_timer(2.0, lambda: rclpy.shutdown())


def main(args=None):
    rclpy.init(args=args)
    node = TestPathPublisher()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
