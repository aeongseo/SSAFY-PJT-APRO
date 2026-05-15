import networkx as nx
import redis as redis_lib
from sqlalchemy.orm import Session

import networkx as nx

from sqlalchemy import func as sa_func

from graph.builder import ENTRY_ID, EXIT_ID, STANDBY_ID
from graph.pathfinder import find_path_without_conflict
from models.parking_record import ParkingRecord
from models.parking_slot import ParkingSlot
from models.robot import Robot
from models.robot_task import RobotTask
from services.robot_service import get_idle_robots

# entry/standby/exit 의 apriltag_id 는 PARKING_COLS 와 무관하게 builder 가 고정한
# 우측 3×3(1~9) 안의 상수다. 시연맵(C=1) 풀맵(C≥2) 모두 동일하게 3/6/9.
ENTRY_NODE   = ENTRY_ID
STANDBY_NODE = STANDBY_ID
EXIT_NODE    = EXIT_ID


def _get_robot_current_node(db: Session, robot: Robot) -> int:
    """
    로봇의 마지막 move 태스크 경로 끝 노드를 현재 위치로 반환한다.
    태스크가 없으면 기본 대기 위치(STANDBY_NODE)를 반환한다.
    """
    last_task = (
        db.query(RobotTask)
        .filter(RobotTask.robot_id == robot.id, RobotTask.path.isnot(None))
        .order_by(RobotTask.id.desc())
        .first()
    )
    if last_task and last_task.path:
        return last_task.path[-1]["apriltag_id"]
    return STANDBY_NODE


def select_best_robot(
    db: Session,
    G: nx.Graph,
    r: redis_lib.Redis,
    target_node: int,
    t_start: float = 0.0,
    speed: float = 60.0,
    candidates: list[Robot] | None = None,
    prefer_idle: bool = True,
    queue_size_fn: "callable | None" = None,
) -> Robot:
    """
    target_node까지 가장 적합한 로봇을 선택한다.

    candidates가 주어지면 해당 목록에서만 선택한다.
    candidates가 None이고 prefer_idle=True(기본값)이면 idle 로봇을 우선 후보로 삼는다.
    idle 로봇이 없으면 전체 로봇을 대상으로 점수화한다.
    idle 로봇이 있지만 모두 경로를 찾지 못하면 RuntimeError가 발생한다.
    (busy 로봇으로 자동 fallback이 필요하면 prefer_idle=False로 호출한다.)

    점수 = (pending 태스크 수 + 큐 대기 수) * 1000 + target_node까지 경로 노드 수
    점수가 낮을수록 우선 선택된다.

    queue_size_fn:
      robot_code 를 받아 해당 로봇의 메모리 큐 대기 항목 수를 반환하는 함수.
      이슈 246: 큐에 이미 쌓여 있지만 아직 RobotTask 행으로 풀리지 않은 작업을
      점수에 반영해 동일 idle 로봇이 중복 선택되는 레이스 컨디션을 방지한다.
      None 이면 큐 크기를 0 으로 본다 (기존 동작과 호환).

    예외: RuntimeError — 선택 가능한 로봇 없음
    """
    if candidates is not None:
        robots = candidates
    elif prefer_idle:
        # idle 로봇을 우선 후보로 삼고, 없으면 전체 로봇을 대상으로 한다.
        idle = get_idle_robots(db)
        robots = idle if idle else db.query(Robot).all()
    else:
        robots = db.query(Robot).all()

    best_robot = None
    min_score = float("inf")

    for robot in robots:
        pending_count = (
            db.query(RobotTask)
            .filter(RobotTask.robot_id == robot.id, RobotTask.status == "pending")
            .count()
        )

        current_node = _get_robot_current_node(db, robot)

        try:
            path, _ = find_path_without_conflict(
                G, r, robot.robot_code, current_node, target_node, t_start, speed
            )
        except Exception:
            continue

        # 메모리 큐에 이미 대기 중인 작업도 부하로 카운트한다.
        # pending RobotTask 만 보면, 큐 단계에 머문 작업이 점수에 빠져 동일 로봇이 중복 선택되는 레이스가 발생한다.
        queue_size = queue_size_fn(robot.robot_code) if queue_size_fn else 0
        score = (pending_count + queue_size) * 1000 + len(path)
        if score < min_score:
            min_score = score
            best_robot = robot

    if best_robot is None:
        raise RuntimeError("할당 가능한 로봇이 없습니다.")

    return best_robot


def _next_seq_start(db: Session, record_id: int) -> int:
    """
    같은 record 에 cancel 된 태스크가 남아 있을 때
    (record_id, seq) 복합 UNIQUE 제약 충돌을 피하기 위해 다음 seq 시작값을 계산한다.

    - 신규 record: 기존 행 없음 → max=NULL → 시작값 1 (기존 동작과 동일)
    - 재시도 record: max(seq)+1 부터 채번하여 cancel 행과 분리

    seq 의미가 "이 record 의 1..4" 에서 "단조 증가 일련번호" 로 확장된다.
    정렬·표시 용도(record.py / task.py)는 ASC 정렬만 사용해 변경 영향 없음.
    """
    max_seq = (
        db.query(sa_func.max(RobotTask.seq))
        .filter(RobotTask.record_id == record_id)
        .scalar()
    )
    return 1 if max_seq is None else max_seq + 1


def plan_entry_tasks(
    db: Session,
    G: nx.Graph,
    r: redis_lib.Redis,
    robot: Robot,
    entry_to_slot_path: list[dict],
    record_id: int,
    t_start: float = 0.0,
    speed: float = 60.0,
) -> list[RobotTask]:
    """
    입차 이벤트용 robot_task 4개를 생성하고 DB에 저장한다.
    [move→entry, lift, move→slot, lower]
    """
    current_node = _get_robot_current_node(db, robot)

    try:
        current_to_entry_path, _ = find_path_without_conflict(
            G, r, robot.robot_code, current_node, ENTRY_NODE, t_start, speed
        )
    except nx.NetworkXNoPath:
        raise RuntimeError(
            f"로봇 {robot.robot_code}: 현재 위치({current_node}) → entry 경로를 찾을 수 없습니다."
        )

    # 같은 record 에 cancel 된 태스크가 남아 있으면 그 위 번호부터 시작 (이슈 240).
    s = _next_seq_start(db, record_id)
    tasks = [
        RobotTask(robot_id=robot.id, record_id=record_id,
                  task_type="move", destination="entry", seq=s,
                  path=current_to_entry_path),
        RobotTask(robot_id=robot.id, record_id=record_id,
                  task_type="lift", seq=s + 1),
        RobotTask(robot_id=robot.id, record_id=record_id,
                  task_type="move", destination="slot", seq=s + 2,
                  path=entry_to_slot_path),
        RobotTask(robot_id=robot.id, record_id=record_id,
                  task_type="lower", seq=s + 3),
    ]

    db.add_all(tasks)
    return tasks


def plan_exit_tasks(
    db: Session,
    G: nx.Graph,
    r: redis_lib.Redis,
    robot: Robot,
    record_id: int,
    t_start: float = 0.0,
    speed: float = 60.0,
) -> list[RobotTask]:
    """
    출차 이벤트용 robot_task 4개를 생성하고 DB에 저장한다.
    [move→slot, lift, move→exit, lower]

    예외: RuntimeError — record 또는 slot 정보 없음
    """
    record = db.query(ParkingRecord).filter(ParkingRecord.id == record_id).first()
    if record is None:
        raise RuntimeError(f"parking_record {record_id}를 찾을 수 없습니다.")

    slot = db.query(ParkingSlot).filter(ParkingSlot.id == record.slot_id).first()
    if slot is None or slot.apriltag_id is None:
        raise RuntimeError(f"슬롯 정보를 찾을 수 없습니다. (record_id={record_id})")

    slot_node    = slot.apriltag_id
    current_node = _get_robot_current_node(db, robot)

    try:
        current_to_slot_path, _ = find_path_without_conflict(
            G, r, robot.robot_code, current_node, slot_node, t_start, speed
        )
    except nx.NetworkXNoPath:
        raise RuntimeError(
            f"로봇 {robot.robot_code}: 현재 위치({current_node}) → 슬롯({slot_node}) 경로를 찾을 수 없습니다."
        )

    try:
        slot_to_exit_path, _ = find_path_without_conflict(
            G, r, robot.robot_code, slot_node, EXIT_NODE, t_start, speed
        )
    except nx.NetworkXNoPath:
        raise RuntimeError(
            f"로봇 {robot.robot_code}: 슬롯({slot_node}) → exit 경로를 찾을 수 없습니다."
        )

    # 같은 record 에 cancel 된 태스크가 남아 있으면 그 위 번호부터 시작 (이슈 240).
    s = _next_seq_start(db, record_id)
    tasks = [
        RobotTask(robot_id=robot.id, record_id=record_id,
                  task_type="move", destination="slot", seq=s,
                  path=current_to_slot_path),
        RobotTask(robot_id=robot.id, record_id=record_id,
                  task_type="lift", seq=s + 1),
        RobotTask(robot_id=robot.id, record_id=record_id,
                  task_type="move", destination="exit", seq=s + 2,
                  path=slot_to_exit_path),
        RobotTask(robot_id=robot.id, record_id=record_id,
                  task_type="lower", seq=s + 3),
    ]

    db.add_all(tasks)
    return tasks
