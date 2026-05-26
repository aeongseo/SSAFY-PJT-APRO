"""로봇 조회 라우터 단위 테스트 (INFRA-280).

대상:
  - routers.robot.list_robots
  - routers.robot.get_robot

estop / resume / history 는 비동기 + MQTT publish 의존이라 단위 테스트 범위 밖.
estop / resume 은 통합 테스트 별도 작업 (281 인증 도입과 함께)에서 다룬다.
history 는 기존 test_robot_history.py 가 커버.
"""
from datetime import datetime, timezone
from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException

from routers.robot import get_robot, list_robots


def _make_robot(
    id: int = 1,
    robot_code: str = "robot1",
    status: str = "idle",
    pair_id: int | None = None,
    pair=None,
):
    r = MagicMock()
    r.id = id
    r.robot_code = robot_code
    r.status = status
    r.pair_id = pair_id
    r.pair = pair
    return r


# ── list_robots ──────────────────────────────────────────────────────────────


def test_list_robots_returns_all_without_filter():
    db = MagicMock()
    q = MagicMock()
    q.order_by.return_value.all.return_value = [
        _make_robot(1, "robot1", "idle", pair_id=2),
        _make_robot(2, "robot2", "moving", pair_id=1),
    ]
    db.query.return_value = q

    resp = list_robots(status=None, db=db)
    assert len(resp.items) == 2
    assert resp.items[0].robot_code == "robot1"
    assert resp.items[0].pair_robot_id == 2


def test_list_robots_applies_status_filter():
    db = MagicMock()
    q = MagicMock()
    q.filter.return_value = q
    q.order_by.return_value.all.return_value = [_make_robot(status="estop")]
    db.query.return_value = q

    resp = list_robots(status="estop", db=db)
    q.filter.assert_called_once()
    assert resp.items[0].status == "estop"


# ── get_robot ────────────────────────────────────────────────────────────────


def test_get_robot_404_when_missing():
    db = MagicMock()
    db.query.return_value.filter.return_value.first.return_value = None

    with pytest.raises(HTTPException) as exc:
        get_robot(robot_id=999, db=db)
    assert exc.value.status_code == 404


def test_get_robot_returns_empty_current_task_when_idle():
    """진행 중 태스크가 없으면 current_task 는 빈 dict 응답 (명세 3-2)."""
    db = MagicMock()
    robot = _make_robot(1, "robot1", "idle")

    # query 호출 순서: robot 존재, in_progress task, latest_loc
    robot_chain = MagicMock()
    robot_chain.filter.return_value.first.return_value = robot

    task_chain = MagicMock()
    task_chain.filter.return_value.order_by.return_value.first.return_value = None  # no in-progress

    loc_chain = MagicMock()
    loc_chain.filter.return_value.order_by.return_value.first.return_value = None  # no location

    db.query.side_effect = [robot_chain, task_chain, loc_chain]

    resp = get_robot(robot_id=1, db=db)
    assert resp.current_task == {}
    assert resp.last_location is None
    assert resp.pair_robot_id is None


def test_get_robot_populates_current_task_when_in_progress():
    db = MagicMock()
    robot = _make_robot(1, "robot1", "moving")

    in_progress = MagicMock()
    in_progress.id = 42
    in_progress.task_type = "move"
    in_progress.destination = "entry"
    in_progress.seq = 1
    in_progress.status = "in_progress"

    robot_chain = MagicMock()
    robot_chain.filter.return_value.first.return_value = robot
    task_chain = MagicMock()
    task_chain.filter.return_value.order_by.return_value.first.return_value = in_progress
    loc_chain = MagicMock()
    loc_chain.filter.return_value.order_by.return_value.first.return_value = None

    db.query.side_effect = [robot_chain, task_chain, loc_chain]

    resp = get_robot(robot_id=1, db=db)
    assert resp.current_task.task_id == 42
    assert resp.current_task.task_type == "move"
    assert resp.current_task.destination == "entry"
    assert resp.current_task.seq == 1


def test_get_robot_includes_pair_info_when_paired():
    db = MagicMock()
    partner = _make_robot(2, "robot2", "idle")
    robot = _make_robot(1, "robot1", "idle", pair_id=2, pair=partner)

    robot_chain = MagicMock()
    robot_chain.filter.return_value.first.return_value = robot
    task_chain = MagicMock()
    task_chain.filter.return_value.order_by.return_value.first.return_value = None
    loc_chain = MagicMock()
    loc_chain.filter.return_value.order_by.return_value.first.return_value = None
    db.query.side_effect = [robot_chain, task_chain, loc_chain]

    resp = get_robot(robot_id=1, db=db)
    assert resp.pair_robot_id == 2
    assert resp.pair_robot_code == "robot2"


def test_get_robot_includes_last_location():
    db = MagicMock()
    robot = _make_robot(1)

    loc = MagicMock()
    loc.pos_x = 2.1
    loc.pos_y = 4.3
    loc.heading = 1.57
    loc.time = datetime(2026, 5, 13, 9, 5, tzinfo=timezone.utc)

    robot_chain = MagicMock()
    robot_chain.filter.return_value.first.return_value = robot
    task_chain = MagicMock()
    task_chain.filter.return_value.order_by.return_value.first.return_value = None
    loc_chain = MagicMock()
    loc_chain.filter.return_value.order_by.return_value.first.return_value = loc
    db.query.side_effect = [robot_chain, task_chain, loc_chain]

    resp = get_robot(robot_id=1, db=db)
    assert resp.last_location is not None
    assert resp.last_location.pos_x == 2.1
    assert resp.last_location.pos_y == 4.3
    assert resp.last_location.heading == 1.57
