"""
동시 입·출차 요청 시 idle 로봇 중복 선택 레이스 컨디션 재현 테스트.

[재현 시나리오]
- idle 로봇 R1, R2 가 존재한다.
- 두 입차 요청이 거의 동시에 도착해 각각 select_best_robot() 을 호출한다.
- 두 호출 사이에 DB 상태(Robot.status, RobotTask pending_count) 가 변하지 않으므로
  점수가 동일해 둘 다 R1 을 선택해 버린다.
- 결과적으로 R2 는 idle 인 채로 놀고, R1 의 큐에는 작업이 두 개 쌓인다.

이 테스트는 "현재 코드에서 같은 로봇이 두 번 선택된다"는 것을 증명한다.
수정 후에는 두 번째 호출이 R2 를 선택하도록 바뀌어야 한다 (3단계에서 수정).
"""

import asyncio
from unittest.mock import MagicMock, patch

from services.path_service import ENTRY_NODE, select_best_robot
from services.task_queue import RobotQueueManager


@patch("services.path_service.find_path_without_conflict")
@patch("services.path_service.get_idle_robots")
def test_race_condition_same_robot_picked_twice(mock_get_idle, mock_find):
    """
    [재현 테스트] 동일 점수 상황에서 select_best_robot 을 두 번 호출하면
    같은 로봇(R1)이 중복 선택된다. — 현재 버그 동작.
    """
    db = MagicMock()

    # idle 로봇 2대: R1, R2. 두 번의 select 호출에서 모두 같은 목록을 본다.
    robot1 = MagicMock(id=1, robot_code="ROBOT-01")
    robot2 = MagicMock(id=2, robot_code="ROBOT-02")
    mock_get_idle.return_value = [robot1, robot2]

    # pending 태스크 count = 0 (DB 상에 RobotTask 가 없음)
    db.query.return_value.filter.return_value.count.return_value = 0
    # _get_robot_current_node: 마지막 태스크 없음 → STANDBY_NODE
    db.query.return_value.filter.return_value.order_by.return_value.first.return_value = None

    # 두 로봇 모두 경로 길이가 동일하다고 가정 → 점수 동률.
    mock_find.return_value = ([{"apriltag_id": 0}, {"apriltag_id": ENTRY_NODE}], 0.0)

    # 첫 번째 요청 → R1 선택
    picked1 = select_best_robot(db=db, G=MagicMock(), r=MagicMock(), target_node=ENTRY_NODE)
    # 두 번째 요청 → DB 상태가 안 바뀌었으니 또 R1 선택 (버그!)
    picked2 = select_best_robot(db=db, G=MagicMock(), r=MagicMock(), target_node=ENTRY_NODE)

    # 현재 동작: 둘 다 같은 로봇 — 레이스 컨디션 재현.
    assert picked1.robot_code == picked2.robot_code == "ROBOT-01", (
        "현재 코드는 큐 대기 항목을 점수에 반영하지 않아 같은 idle 로봇을 중복 선택한다."
    )


# ── 수정 검증 ────────────────────────────────────────────────────────────────

@patch("services.path_service.find_path_without_conflict")
@patch("services.path_service.get_idle_robots")
def test_fix_score_correction_distributes_across_robots(mock_get_idle, mock_find):
    """
    [수정 검증 1] queue_size_fn 을 주입하면 두 번째 select 는 큐 크기가
    이미 1인 R1 을 피하고 R2 를 선택한다. — 점수 보정 단독 동작.
    """
    db = MagicMock()

    robot1 = MagicMock(id=1, robot_code="ROBOT-01")
    robot2 = MagicMock(id=2, robot_code="ROBOT-02")
    mock_get_idle.return_value = [robot1, robot2]

    db.query.return_value.filter.return_value.count.return_value = 0
    db.query.return_value.filter.return_value.order_by.return_value.first.return_value = None
    mock_find.return_value = ([{"apriltag_id": 0}, {"apriltag_id": ENTRY_NODE}], 0.0)

    # 라우터가 하듯이 RobotQueueManager 인스턴스의 queue_size 를 콜백으로 주입한다.
    rqm = RobotQueueManager()

    # 1차 선택 → 빈 큐 기준, R1 (반복 첫 항목) 선택.
    picked1 = select_best_robot(
        db=db, G=MagicMock(), r=MagicMock(), target_node=ENTRY_NODE,
        queue_size_fn=rqm.queue_size,
    )
    # 라우터에서 enqueue 가 일어난 것처럼 R1 큐에 항목을 하나 넣는다.
    asyncio.run(rqm.enqueue_entry(picked1.robot_code, record_id=100))

    # 2차 선택 → 이제 R1 의 점수가 +1000 증가, R2 가 더 낮은 점수.
    picked2 = select_best_robot(
        db=db, G=MagicMock(), r=MagicMock(), target_node=ENTRY_NODE,
        queue_size_fn=rqm.queue_size,
    )

    assert picked1.robot_code == "ROBOT-01"
    assert picked2.robot_code == "ROBOT-02", (
        "큐 크기를 점수에 반영하면 두 번째 호출은 비어 있는 다른 로봇을 골라야 한다."
    )


@patch("services.path_service.find_path_without_conflict")
@patch("services.path_service.get_idle_robots")
def test_fix_lock_serializes_concurrent_select_and_enqueue(mock_get_idle, mock_find):
    """
    [수정 검증 2] 진짜 동시 호출(asyncio.gather)에서도 락이 select+enqueue 를
    직렬화하여 두 요청이 서로 다른 로봇에 분산된다.

    락이 없으면 두 코루틴이 select 단계를 먼저 마치고 enqueue 로 넘어가
    둘 다 R1 을 선택할 수 있다 (1단계 재현 테스트 참조).
    """
    db = MagicMock()

    robot1 = MagicMock(id=1, robot_code="ROBOT-01")
    robot2 = MagicMock(id=2, robot_code="ROBOT-02")
    mock_get_idle.return_value = [robot1, robot2]

    db.query.return_value.filter.return_value.count.return_value = 0
    db.query.return_value.filter.return_value.order_by.return_value.first.return_value = None
    mock_find.return_value = ([{"apriltag_id": 0}, {"apriltag_id": ENTRY_NODE}], 0.0)

    rqm = RobotQueueManager()

    async def request(record_id: int):
        """라우터의 select+enqueue 핵심 구간을 흉내낸다."""
        async with rqm.assignment_lock:
            picked = select_best_robot(
                db=db, G=MagicMock(), r=MagicMock(), target_node=ENTRY_NODE,
                queue_size_fn=rqm.queue_size,
            )
            await rqm.enqueue_entry(picked.robot_code, record_id)
            return picked.robot_code

    # 두 요청을 동시에 발사 — asyncio.run 으로 이벤트 루프를 띄워 gather 한다.
    async def fire_both():
        return await asyncio.gather(request(1), request(2))

    code1, code2 = asyncio.run(fire_both())

    # 락 + 점수 보정이 함께 작동해야만 둘이 갈린다.
    assert {code1, code2} == {"ROBOT-01", "ROBOT-02"}, (
        f"동시 요청이 서로 다른 로봇에 분산돼야 한다. got=({code1}, {code2})"
    )
