"""ROS topic subscribers → VDA5050 state JSON 필드 통합 (S14P31A109-118).

mqtt_client_node가 1Hz로 state publish 시 본 aggregator에서 최신 값을 조회.

구독 토픽:
  /odom (nav_msgs/Odometry)              → agvPosition.x, y, theta
  /follower/status (apro_interfaces/FollowerStatus) → robotStatus, driving
  /wheel_omega (std_msgs/Float32MultiArray, 4륜)    → driving 보강
  /robot_status (std_msgs/UInt8MultiArray, STM32 0x210) → estop / fault_bits

Q11: mapId는 Order에서 받은 값을 그대로 다시 publish (label) — set_map_id() 호출로 갱신.
Q6: pause/resume 미구현 — estop만 paused=True 매핑.
"""
import math
from typing import Optional

from apro_interfaces.msg import FollowerStatus
from nav_msgs.msg import Odometry
from rclpy.node import Node
from std_msgs.msg import Float32MultiArray, UInt8MultiArray

from apro_mqtt_bridge.vda5050_schemas import AgvPosition, RobotStatus


def _quaternion_to_yaw(qx: float, qy: float, qz: float, qw: float) -> float:
    """ROS quaternion → yaw (rad)."""
    siny_cosp = 2.0 * (qw * qz + qx * qy)
    cosy_cosp = 1.0 - 2.0 * (qy * qy + qz * qz)
    return math.atan2(siny_cosp, cosy_cosp)


class StateAggregator:
    """ROS topic 구독 → VDA5050 state JSON 필드 통합."""

    def __init__(self, node: Node, default_map_id: str = ''):
        self._node = node
        self._position = AgvPosition(
            mapId=default_map_id, positionInitialized=False,
        )
        self._driving = False
        self._robot_status = RobotStatus.IDLE
        self._stm32_state: Optional[int] = None
        self._stm32_fault_bits: int = 0

        # ROS subscribers
        self._sub_odom = node.create_subscription(
            Odometry, '/odom', self._on_odom, 10,
        )
        self._sub_fb_status = node.create_subscription(
            FollowerStatus, '/follower/status', self._on_fb_status, 10,
        )
        self._sub_wheel_omega = node.create_subscription(
            Float32MultiArray, '/wheel_omega', self._on_wheel_omega, 10,
        )
        self._sub_robot_status = node.create_subscription(
            UInt8MultiArray, '/robot_status', self._on_robot_status, 10,
        )

    # ────── Public accessors (mqtt_client_node에서 query) ──────

    @property
    def position(self) -> AgvPosition:
        return self._position

    @property
    def driving(self) -> bool:
        return self._driving

    @property
    def robot_status(self) -> RobotStatus:
        return self._robot_status

    @property
    def paused(self) -> bool:
        # Q6: pause/resume 미구현 — estop만 paused로 매핑
        return self._stm32_state == 2

    @property
    def stm32_fault_bits(self) -> int:
        """STM32 0x210의 fault_bits LE uint16 (error_collector가 참조)."""
        return self._stm32_fault_bits

    def set_map_id(self, map_id: str):
        """Order에서 받은 mapId를 state.position.mapId로 재발행 (Q11 label)."""
        if map_id:
            self._position.mapId = map_id

    # ────── ROS callbacks ──────

    def _on_odom(self, msg: Odometry):
        p = msg.pose.pose.position
        q = msg.pose.pose.orientation
        self._position = AgvPosition(
            x=float(p.x),
            y=float(p.y),
            theta=_quaternion_to_yaw(q.x, q.y, q.z, q.w),
            mapId=self._position.mapId,
            positionInitialized=True,
        )

    def _on_fb_status(self, msg: FollowerStatus):
        # FollowerStatus.state → RobotStatus + driving
        # (apro_interfaces/FollowerStatus의 상수 사용)
        if msg.state == FollowerStatus.STATE_FOLLOWING:
            self._robot_status = RobotStatus.MOVING
            self._driving = True
        elif msg.state in (FollowerStatus.STATE_ARRIVED,
                           FollowerStatus.STATE_IDLE):
            # ARRIVED, IDLE 둘 다 정지 상태
            if self._robot_status != RobotStatus.ESTOP:
                self._robot_status = RobotStatus.IDLE
            self._driving = False
        else:
            # STOPPED_DEVIATION 등 — 정지 + IDLE 유지
            self._driving = False

    def _on_wheel_omega(self, msg: Float32MultiArray):
        # 4륜 ω 합산이 임계치 이상이면 driving=True (보조)
        if len(msg.data) == 4:
            total_omega = sum(abs(v) for v in msg.data)
            if total_omega > 0.1:  # rad/s
                self._driving = True

    def _on_robot_status(self, msg: UInt8MultiArray):
        # apro_can_bridge의 /robot_status: [state, err, lift, batt, fault_lo, fault_hi, counter]
        if len(msg.data) >= 6:
            self._stm32_state = int(msg.data[0])
            self._stm32_fault_bits = (
                int(msg.data[4]) | (int(msg.data[5]) << 8)
            )
            if self._stm32_state == 2:  # STM32 ESTOP active
                self._robot_status = RobotStatus.ESTOP
                self._driving = False
