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
  square         — 1m 정사각형 경로 (전진 + 직각 회전)
  diagonal       — 사선 경로 (메카넘 사선 검증용)
  forward        — 단순 직선 1m
  to_entry       — Task 5 입차 시연 1단계: pair_center (0,0)→(0, 0.875) standby→entry
  to_slot_p1_7   — Task 5 입차 시연 2단계: (0, 0.875)→(-1.575, 0.875) entry→slot P1-7
  to_standby_from_slot — 슬롯 → 대기구역 복귀 (빈 페어, 첫 segment REVERSE)
  full_park      — to_entry + to_slot_p1_7 합본 (한 번에 발행, follower 가 모두 추종)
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


def _build_to_entry_path():
    """Task 5 — 풀맵 standby → entry, graph 노드 경유 (실제 BE 경로와 일치).

    Graph 경로 (페어 yaw=π/2 유지, 모드 분해):
      standby(0,0)        → aisle1_r(-0.875, 0)        : 월드 -x, 모드=STRAFE_LEFT
      aisle1_r(-0.875,0)  → corr_p1(-0.875, 0.875)     : 월드 +y, 모드=FORWARD
      corr_p1(-0.875,0.875) → entry(0, 0.875)          : 월드 +x, 모드=STRAFE_RIGHT
    """
    return [
        _wp('standby',  0.0,    0.0),
        _wp('aisle1_r', -0.875, 0.0),
        _wp('corr_p1',  -0.875, 0.875),
        _wp('entry',     0.0,   0.875),
        _wp('entry_stop', 0.0,  0.875, action=Waypoint.ACTION_STOP),
    ]


def _build_to_slot_p1_7_path():
    """Task 5 — 풀맵 entry → slot P1-7, 남쪽 진입으로 차량 정렬.

    경로 (그래프 따라):
      entry(0, 0.875) → corr_p1(-0.875, 0.875)  : 서쪽
                      → aisle1_r(-0.875, 0)     : 남쪽
                      → aisle1[6](-1.575, 0)    : 서쪽
                      → SLOT P1-7(-1.575, 0.875): 북쪽 ← 슬롯에 남→북 진입

    이유: 슬롯 크기 0.5m(x) × 0.875m(y). 차량 0.4×0.8 이 슬롯 안에 들어가려면
    차량 길이(0.8)가 y축이어야 함 → 페어 yaw=π/2 (북쪽 향함) → 차량 yaw=π/2.
    """
    return [
        _wp('entry',     0.0,    0.875),
        _wp('corr_p1',   -0.875, 0.875),
        _wp('aisle1_r',  -0.875, 0.0),
        _wp('aisle1_6',  -1.575, 0.0),
        _wp('slot_p17',  -1.575, 0.875),
        _wp('slot_stop', -1.575, 0.875, action=Waypoint.ACTION_STOP),
    ]


def _build_to_standby_from_slot_path():
    """Task 5 — 슬롯 P1-7 → 대기구역 복귀 (빈 페어).

    경로 (그래프 역방향, 페어 yaw=π/2 유지):
      slot_p17(-1.575, 0.875) → aisle1_6(-1.575, 0)  : 남쪽 (yaw_err=π → REVERSE)
                              → aisle1_r(-0.875, 0) : 동쪽 (ROTATE 후 FORWARD)
                              → standby(0, 0)       : 동쪽 (계속 FORWARD)

    첫 segment 는 슬롯 안에서 REVERSE 로 빠져나오기 (컨트롤러 v3 의 REVERSE 우선 로직).
    """
    return [
        _wp('slot_p17',  -1.575, 0.875),
        _wp('aisle1_6',  -1.575, 0.0),
        _wp('aisle1_r',  -0.875, 0.0),
        _wp('standby',    0.0,   0.0),
        _wp('standby_stop', 0.0, 0.0, action=Waypoint.ACTION_STOP),
    ]


def _build_full_park_path():
    """Task 5 — standby → entry → slot 한 번에. 그래프 전체 경유.

    pickup 시 페어 yaw=0 (동쪽, 차량 yaw=0 spawn 과 정렬),
    park 시 페어 yaw=π/2 (북쪽, 차량 길이 = 슬롯 길이 정렬).
    """
    return [
        _wp('standby',   0.0,    0.0),
        _wp('aisle1_r', -0.875,  0.0),
        _wp('corr_p1',  -0.875,  0.875),
        _wp('entry',     0.0,    0.875),
        _wp('corr_p1_2', -0.875, 0.875),
        _wp('aisle1_r2', -0.875, 0.0),
        _wp('aisle1_6', -1.575,  0.0),
        _wp('slot_p17', -1.575,  0.875),
        _wp('slot_stop', -1.575, 0.875, action=Waypoint.ACTION_STOP),
    ]


class TestPathPublisher(Node):

    def __init__(self):
        super().__init__('test_path_publisher')
        self.declare_parameter('shape', 'square')
        self.declare_parameter('start_x', -1.5)
        self.declare_parameter('start_y', 1.0)
        self.declare_parameter('side', 1.0)
        self.declare_parameter('order_id', 'sim-test-01')
        # Task 5: 페이즈별 다른 토픽
        #   pre-LIFT 독립 모드 → /robot1/follower/path 또는 /robot2/follower/path
        #   post-LIFT 페어 모드 → /robot1/follower/path (leader)
        self.declare_parameter('target_topic', '/pair/path')

        shape = self.get_parameter('shape').value
        sx = self.get_parameter('start_x').value
        sy = self.get_parameter('start_y').value
        side = self.get_parameter('side').value
        order_id = self.get_parameter('order_id').value
        target_topic = self.get_parameter('target_topic').value

        # follower 가 TRANSIENT_LOCAL 로 받는 path QoS 와 매칭 (late-join 대응)
        path_qos = QoSProfile(
            reliability=QoSReliabilityPolicy.RELIABLE,
            durability=QoSDurabilityPolicy.TRANSIENT_LOCAL,
            history=QoSHistoryPolicy.KEEP_LAST,
            depth=1,
        )
        # target_topic 으로 발행. apro_waypoint_follower 의 follower_node 가
        # /follower/path 를 구독하며, launch 에서 namespace 별 remap 됨:
        #   robot1 → /robot1/follower/path
        #   robot2 → /robot2/follower/path
        self.pub = self.create_publisher(WaypointPath, target_topic, path_qos)

        if shape == 'square':
            wps = _build_square_path(sx, sy, side)
        elif shape == 'diagonal':
            wps = _build_diagonal_path(sx, sy, side)
        elif shape == 'forward':
            wps = _build_forward_path(sx, sy, side)
        elif shape == 'to_entry':
            wps = _build_to_entry_path()
        elif shape == 'to_slot_p1_7':
            wps = _build_to_slot_p1_7_path()
        elif shape == 'to_standby_from_slot':
            wps = _build_to_standby_from_slot_path()
        elif shape == 'full_park':
            wps = _build_full_park_path()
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
