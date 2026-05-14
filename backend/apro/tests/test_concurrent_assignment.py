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

from unittest.mock import MagicMock, patch

from services.path_service import ENTRY_NODE, select_best_robot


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
