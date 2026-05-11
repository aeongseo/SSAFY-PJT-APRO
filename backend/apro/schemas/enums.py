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
