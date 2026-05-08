"""
로봇 상태 조회 서비스.

Robot.status 컬럼 정의:
  idle          → 작업 없음
  moving        → 이동 태스크 실행 중
  moving_done   → 이동 완료, 다음 태스크 대기 중
  lifting       → 리프트 올리는 중
  lifting_done  → 리프트 완료, 다음 태스크 대기 중
  lowering      → 리프트 내리는 중
  lowering_done → 리프트 내림 완료, 다음 태스크 대기 중
  estop         → 비상 정지 (수동 해제 필요)

dispatcher는 estop을 제외한 모든 상태에서 MQTT를 발행할 수 있다.
로봇은 수신한 태스크를 내부적으로 순서대로 실행한다.
"""

from sqlalchemy.orm import Session

from models.robot import Robot

# 새 job 배정이 가능한 상태
ASSIGNABLE_STATUS = {"idle"}

# 현재 작업 중인 상태 (job 진행 중)
BUSY_STATUSES = {"moving", "lifting", "lowering"}

# 단계 완료 후 다음 태스크 대기 상태 (job 진행 중)
STEP_DONE_STATUSES = {"moving_done", "lifting_done", "lowering_done"}

# 배정 불가 상태
UNAVAILABLE_STATUSES = {"estop"}


def get_idle_robots(db: Session) -> list[Robot]:
    """새 job을 배정할 수 있는 idle 로봇 목록을 반환한다."""
    return db.query(Robot).filter(Robot.status == "idle").all()


def is_idle(robot: Robot) -> bool:
    """로봇이 새 job을 받을 수 있는 상태인지 확인한다."""
    return robot.status in ASSIGNABLE_STATUS


def is_busy(robot: Robot) -> bool:
    """로봇이 현재 태스크를 실행 중인지 확인한다."""
    return robot.status in BUSY_STATUSES | STEP_DONE_STATUSES


def is_unavailable(robot: Robot) -> bool:
    """로봇이 비상 정지 등으로 배정 불가 상태인지 확인한다."""
    return robot.status in UNAVAILABLE_STATUSES


def get_robots_by_status(db: Session) -> dict[str, list[Robot]]:
    """
    전체 로봇을 상태별로 그룹화해 반환한다.
    서버 모니터링 및 디버깅에 사용한다.
    """
    robots = db.query(Robot).all()
    result: dict[str, list[Robot]] = {
        "idle": [],
        "busy": [],
        "unavailable": [],
    }
    for robot in robots:
        if is_idle(robot):
            result["idle"].append(robot)
        elif is_unavailable(robot):
            result["unavailable"].append(robot)
        else:
            result["busy"].append(robot)
    return result
