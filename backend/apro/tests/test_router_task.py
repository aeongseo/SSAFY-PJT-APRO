"""태스크 라우터 단위 테스트 (INFRA-280).

대상:
  - routers.task.list_tasks
  - routers.task.get_task
  - routers.task.cancel_task

DB 의존성은 MagicMock 으로 끊는다.
"""
from datetime import datetime, timezone
from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException

from routers.task import cancel_task, get_task, list_tasks


def _make_task(
    id: int = 1,
    robot_id: int = 1,
    record_id: int | None = None,
    task_type: str = "move",
    seq: int = 1,
    status: str = "pending",
    destination: str | None = "entry",
    path: list | None = None,
    started_at: datetime | None = None,
    completed_at: datetime | None = None,
):
    t = MagicMock()
    t.id = id
    t.robot_id = robot_id
    t.record_id = record_id
    t.task_type = task_type
    t.seq = seq
    t.status = status
    t.destination = destination
    t.path = path
    t.started_at = started_at
    t.completed_at = completed_at
    return t


def _stub_query(rows):
    q = MagicMock()
    q.filter.return_value = q
    q.order_by.return_value = q
    q.all.return_value = rows
    return q


# ── list_tasks ───────────────────────────────────────────────────────────────


def test_list_tasks_returns_all_without_filter():
    db = MagicMock()
    db.query.return_value = _stub_query([
        _make_task(1, status="done"),
        _make_task(2, status="pending"),
    ])
    resp = list_tasks(robot_id=None, status=None, record_id=None, db=db)
    assert len(resp.items) == 2
    assert resp.items[0].task_id == 1


def test_list_tasks_applies_robot_id_filter():
    db = MagicMock()
    stub = _stub_query([_make_task(robot_id=7)])
    db.query.return_value = stub
    resp = list_tasks(robot_id=7, status=None, record_id=None, db=db)
    assert stub.filter.call_count >= 1
    assert resp.items[0].robot_id == 7


def test_list_tasks_priority_defaults_to_zero():
    """RobotTask 모델에 priority 컬럼이 없어 응답은 0 으로 고정."""
    db = MagicMock()
    db.query.return_value = _stub_query([_make_task()])
    resp = list_tasks(robot_id=None, status=None, record_id=None, db=db)
    assert resp.items[0].priority == 0


# ── get_task ─────────────────────────────────────────────────────────────────


def test_get_task_404_when_missing():
    db = MagicMock()
    db.query.return_value.filter.return_value.first.return_value = None
    with pytest.raises(HTTPException) as exc:
        get_task(task_id=999, db=db)
    assert exc.value.status_code == 404


def test_get_task_returns_none_path_when_lift_lower():
    """lift/lower 태스크는 path NULL → 응답 path 도 None."""
    db = MagicMock()
    db.query.return_value.filter.return_value.first.return_value = _make_task(
        task_type="lift", path=None, destination=None,
    )
    resp = get_task(task_id=1, db=db)
    assert resp.path is None
    assert resp.task_type == "lift"


def test_get_task_extracts_pos_xy_from_path_json():
    """move 태스크의 path JSON 에서 좌표만 추출."""
    db = MagicMock()
    db.query.return_value.filter.return_value.first.return_value = _make_task(
        task_type="move",
        path=[
            {"apriltag_id": 1, "pos_x": 0.0, "pos_y": 0.0},
            {"apriltag_id": 2, "pos_x": 60.0, "pos_y": 0.0},
        ],
    )
    resp = get_task(task_id=1, db=db)
    assert len(resp.path) == 2
    assert resp.path[0].pos_x == 0.0
    assert resp.path[1].pos_x == 60.0


# ── cancel_task ──────────────────────────────────────────────────────────────


def test_cancel_404_when_missing():
    db = MagicMock()
    db.query.return_value.filter.return_value.first.return_value = None
    with pytest.raises(HTTPException) as exc:
        cancel_task(task_id=999, db=db)
    assert exc.value.status_code == 404


@pytest.mark.parametrize("status", ["done", "cancelled"])
def test_cancel_409_when_terminal_state(status):
    db = MagicMock()
    db.query.return_value.filter.return_value.first.return_value = _make_task(status=status)
    with pytest.raises(HTTPException) as exc:
        cancel_task(task_id=1, db=db)
    assert exc.value.status_code == 409


def test_cancel_pending_task_succeeds():
    db = MagicMock()
    task = _make_task(status="pending")
    db.query.return_value.filter.return_value.first.return_value = task

    resp = cancel_task(task_id=1, db=db)

    assert task.status == "cancelled"
    db.commit.assert_called_once()
    assert resp.task_id == 1
    assert resp.status == "cancelled"


def test_cancel_in_progress_requires_estop_robot():
    """in_progress 태스크는 로봇이 estop 일 때만 취소 허용."""
    db = MagicMock()
    task = _make_task(status="in_progress", robot_id=5)
    robot = MagicMock()
    robot.id = 5
    robot.status = "moving"  # estop 아님

    # 첫 번째 query → task, 두 번째 query → robot
    task_chain = MagicMock()
    task_chain.filter.return_value.first.return_value = task
    robot_chain = MagicMock()
    robot_chain.filter.return_value.first.return_value = robot
    db.query.side_effect = [task_chain, robot_chain]

    with pytest.raises(HTTPException) as exc:
        cancel_task(task_id=1, db=db)
    assert exc.value.status_code == 409


def test_cancel_in_progress_succeeds_when_robot_in_estop():
    db = MagicMock()
    task = _make_task(status="in_progress", robot_id=5)
    robot = MagicMock()
    robot.id = 5
    robot.status = "estop"

    task_chain = MagicMock()
    task_chain.filter.return_value.first.return_value = task
    robot_chain = MagicMock()
    robot_chain.filter.return_value.first.return_value = robot
    db.query.side_effect = [task_chain, robot_chain]

    resp = cancel_task(task_id=1, db=db)
    assert task.status == "cancelled"
    assert resp.status == "cancelled"
