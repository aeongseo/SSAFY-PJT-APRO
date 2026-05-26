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

import logging

from sqlalchemy.orm import Session

from models.robot import Robot

logger = logging.getLogger(__name__)

# 새 job 배정이 가능한 상태
ASSIGNABLE_STATUS = {"idle"}

# 현재 작업 중인 상태 (job 진행 중)
BUSY_STATUSES = {"moving", "lifting", "lowering"}

# 단계 완료 후 다음 태스크 대기 상태 (job 진행 중)
STEP_DONE_STATUSES = {"moving_done", "lifting_done", "lowering_done"}

# 배정 불가 상태
# offline 로봇은 dispatcher 에서 dispatch하지 않는다.
# MQTT 재연결 후 별도 복구 흐름에서 미완 order를 같은 (orderId, orderUpdateId)로
# 재발행하므로 큐에서 빼서는 안 된다.
UNAVAILABLE_STATUSES = {"estop", "offline"}


def get_idle_robots(db: Session) -> list[Robot]:
    """새 job을 배정할 수 있는 idle 로봇 목록을 반환한다.

    페어 내 follower 로봇은 서버에서 태스크를 직접 받지 않고 리더가 보내는
    속도값으로만 움직이므로 후보에서 제외한다. 단독 로봇은 모델 기본값이
    leader 이므로 자연스럽게 포함된다.
    """
    return (
        db.query(Robot)
        .filter(Robot.status == "idle")
        .filter(Robot.robot_role == "leader")
        .all()
    )


def is_idle(robot: Robot) -> bool:
    """로봇이 새 job을 받을 수 있는 상태인지 확인한다."""
    return robot.status in ASSIGNABLE_STATUS


def is_busy(robot: Robot) -> bool:
    """로봇이 현재 태스크를 실행 중인지 확인한다."""
    return robot.status in BUSY_STATUSES | STEP_DONE_STATUSES


def is_unavailable(robot: Robot) -> bool:
    """로봇이 비상 정지 등으로 배정 불가 상태인지 확인한다."""
    return robot.status in UNAVAILABLE_STATUSES


def get_pair(robot: Robot) -> Robot | None:
    """
    로봇의 짝 로봇을 반환한다. 페어가 설정되지 않았으면 None.

    ORM relationship 을 그대로 사용하므로 lazy-load 가 발생할 수 있다.
    호출 측이 같은 세션 컨텍스트 안에 있는지 확인할 것.
    """
    return robot.pair


def is_pair_mutual(robot: Robot) -> bool:
    """
    페어가 양방향으로 올바르게 매핑됐는지 확인한다.

    조건:
      - robot.pair 가 존재한다 (편측 NULL 아님)
      - robot.pair.pair 가 다시 robot 본인을 가리킨다 (상호 참조)

    하나라도 깨지면 False. UNIQUE 제약은 "한 짝 이상 가짐"만 막을 뿐
    "서로를 가리키는지"까지는 강제하지 못하므로 이 함수로 보완한다.
    """
    partner = robot.pair
    if partner is None:
        return False
    return partner.pair_id == robot.id


def validate_all_pairs(db: Session) -> list[Robot]:
    """
    전체 로봇 중 페어 무결성이 깨진 로봇 목록을 반환한다.

    "깨진" 판정 기준:
      - pair_id 가 NULL 이 아닌데 상대 로봇이 본인을 가리키지 않는 경우
      - pair_id 가 NULL 인 로봇은 "페어 미설정" 으로 보고 깨진 것으로 치지 않음
        (신규 도입/페어 해제 상태를 정상으로 허용하기 위함)

    운영 중 SQL 직접 수정 등으로 데이터가 어긋났을 때 조기 발견용.
    """
    broken: list[Robot] = []
    robots = db.query(Robot).all()
    for robot in robots:
        if robot.pair_id is None:
            continue
        if not is_pair_mutual(robot):
            broken.append(robot)
    return broken


def log_pair_integrity_on_startup(db: Session) -> None:
    """
    애플리케이션 부팅 시 호출해 페어 무결성을 점검하고 결과를 로깅한다.

    깨진 페어가 있어도 부팅을 막지는 않는다 (운영 중 페어 작업 진행이
    완전히 차단되는 것을 피하기 위함). 다만 WARNING 로그로 즉시 인지 가능.
    """
    broken = validate_all_pairs(db)
    if not broken:
        logger.info("[pair-integrity] 모든 로봇 페어가 정상입니다.")
        return

    for robot in broken:
        logger.warning(
            "[pair-integrity] 로봇 %s(id=%s) 의 페어가 깨져 있습니다. "
            "pair_id=%s 이지만 상대가 본인을 가리키지 않습니다.",
            robot.robot_code, robot.id, robot.pair_id,
        )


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
