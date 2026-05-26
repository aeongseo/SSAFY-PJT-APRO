"""ROS topic 모니터링 → VDA5050 state.errors[] 통합 (S14P31A109-118).

6종 errorType (사용자 결정):
  sensor_error          ← STM32 fault_bits (apro_can_bridge /robot_status)
  pair_disconnected     ← (TODO) /pair/leader_pose 등 토픽 timeout 추적
  alignment_failed      ← (TODO) AprilTag 정렬 실패 detect
  apriltag_timeout      ← (TODO) apriltag_ros 미연동 단계
  path_deviation        ← FollowerStatus.state == STATE_STOPPED_DEVIATION
  manual_stop           ← (TODO) 수동 정지 detect

mqtt_client_node가 state publish 시 본 collector에서 current_errors() query.
"""
from typing import List, Optional

from apro_interfaces.msg import FollowerStatus
from rclpy.node import Node

from apro_mqtt_bridge.state_aggregator import StateAggregator
from apro_mqtt_bridge.vda5050_schemas import (
    ErrorLevel,
    ErrorReference,
    ErrorType,
    StateError,
)


class ErrorCollector:
    """ROS topic 모니터링 → state.errors 통합."""

    def __init__(self, node: Node, aggregator: StateAggregator):
        self._node = node
        self._aggregator = aggregator

        self._path_deviation = False
        self._path_deviation_msg: Optional[str] = None
        self._current_task_id: Optional[int] = None

        # ROS subscribers (detect 채널)
        self._sub_fb_status = node.create_subscription(
            FollowerStatus, '/follower/status', self._on_fb_status, 10,
        )

    # ────── Public API ──────

    def set_current_task_id(self, task_id: Optional[int]):
        """state.errors[].errorReferences에 taskId 채우기 위함."""
        self._current_task_id = task_id

    def current_errors(self) -> List[StateError]:
        """현재 활성 에러 리스트 (state.errors[]에 들어갈 값).

        정상이면 빈 리스트.
        """
        errors: List[StateError] = []

        # 1) STM32 fault_bits — sensor_error 매핑
        # bit0은 estop 자체 (paused로 매핑되므로 errors엔 포함 안 함)
        fb = self._aggregator.stm32_fault_bits
        sensor_fault = fb & ~0x0001
        if sensor_fault != 0:
            errors.append(StateError(
                errorType=ErrorType.SENSOR_ERROR,
                errorLevel=ErrorLevel.WARNING,
                errorDescription=f'STM32 fault_bits=0x{fb:04X}',
            ))

        # 2) FollowerStatus STATE_STOPPED_DEVIATION → path_deviation
        if self._path_deviation:
            errors.append(StateError(
                errorType=ErrorType.PATH_DEVIATION,
                errorLevel=ErrorLevel.WARNING,
                errorDescription=self._path_deviation_msg,
            ))

        # TODO (다음 단계):
        #   - pair_disconnected: leader/follower 토픽 timeout 추적
        #   - alignment_failed: AprilTag 정렬 실패 detect
        #   - apriltag_timeout: apriltag_ros 연동 후
        #   - manual_stop: 수동 정지 (속도 0 + 위치 변화 없음 N초)

        # taskId references 추가 (모든 active error에 공통)
        if self._current_task_id is not None:
            for err in errors:
                err.errorReferences.append(ErrorReference(
                    referenceKey='taskId',
                    referenceValue=str(self._current_task_id),
                ))

        return errors

    # ────── ROS callbacks ──────

    def _on_fb_status(self, msg: FollowerStatus):
        self._path_deviation = (
            msg.state == FollowerStatus.STATE_STOPPED_DEVIATION
        )
        self._path_deviation_msg = msg.message if msg.message else None
