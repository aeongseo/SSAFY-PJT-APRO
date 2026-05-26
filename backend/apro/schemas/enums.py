"""도메인 enum 단일 정의 모듈.

ERD의 enum 컬럼과 1:1로 대응한다. 신규 상태값 추가/변경 시 이 파일을 먼저 수정한 뒤
DB 마이그레이션과 라우터/서비스의 의존부를 갱신한다.
"""
from typing import Literal


# parking_slot.status
SlotStatus = Literal["available", "occupied", "reserved"]

# parking_record.parking_status
ParkingStatus = Literal[
    "unassigned", "assigned", "parked", "retrieve_requested", "retrieved"
]

# parking_record.entry_status
EntryStatus = Literal["confirmed", "rejected"]

# robot_task.task_type
TaskType = Literal["move", "lift", "lower"]

# robot_task.status
TaskStatus = Literal["pending", "in_progress", "done", "cancelled"]

# apriltag.zone
AprilTagZone = Literal["entry", "slot", "exit", "standby"]

# robot.status
# offline 은 connection LWT(브로커-로봇 연결 끊김) 트리거 시 진입하는 상태
RobotStatus = Literal[
    "idle",
    "moving",
    "moving_done",
    "lifting",
    "lifting_done",
    "lowering",
    "lowering_done",
    "estop",
    "offline",
]

# emergency_log.reason
# manual_stop 은 사용자 수동 E-stop, 나머지는 로봇/시스템이 자동으로 기록
EmergencyReason = Literal[
    "sensor_error",
    "pair_disconnected",
    "alignment_failed",
    "apriltag_timeout",
    "path_deviation",
    "manual_stop",
]
