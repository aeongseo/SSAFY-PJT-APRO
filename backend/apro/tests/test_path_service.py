import networkx as nx
import pytest
from unittest.mock import MagicMock, patch

from services.path_service import (
    _get_robot_current_node,
    plan_entry_tasks,
    plan_exit_tasks,
    ENTRY_NODE,
    EXIT_NODE,
    STANDBY_NODE,
)


# ── _get_robot_current_node ──────────────────────────────────────────────────

def test_get_robot_current_node_returns_last_path_node():
    """마지막 move 태스크의 path 끝 노드를 반환한다."""
    db = MagicMock()
    robot = MagicMock(id=1)

    mock_task = MagicMock()
    mock_task.path = [
        {"apriltag_id": 5,  "pos_x": 0.0,  "pos_y": 0.0},
        {"apriltag_id": 12, "pos_x": 60.0, "pos_y": 0.0},
    ]
    db.query.return_value.filter.return_value.order_by.return_value.first.return_value = mock_task

    assert _get_robot_current_node(db, robot) == 12


def test_get_robot_current_node_returns_standby_when_no_task():
    """태스크가 없으면 STANDBY_NODE를 반환한다."""
    db = MagicMock()
    robot = MagicMock(id=1)

    db.query.return_value.filter.return_value.order_by.return_value.first.return_value = None

    assert _get_robot_current_node(db, robot) == STANDBY_NODE


# ── plan_entry_tasks ─────────────────────────────────────────────────────────

@patch("services.path_service.find_path_without_conflict")
def test_plan_entry_tasks_creates_four_tasks(mock_find):
    """입차 태스크 4개(move→entry, lift, move→slot, lower)가 순서대로 생성된다."""
    db = MagicMock()
    robot = MagicMock(id=1, robot_code="ROBOT-01")

    # _get_robot_current_node: 태스크 없음 → STANDBY_NODE
    db.query.return_value.filter.return_value.order_by.return_value.first.return_value = None
    # _next_seq_start: 신규 record → max(seq)=NULL → 시작 1
    db.query.return_value.filter.return_value.scalar.return_value = None

    entry_path = [{"apriltag_id": STANDBY_NODE}, {"apriltag_id": ENTRY_NODE}]
    slot_path  = [{"apriltag_id": ENTRY_NODE}, {"apriltag_id": 3}]
    mock_find.return_value = (entry_path, 0.0)

    tasks = plan_entry_tasks(
        db=db, G=MagicMock(), r=MagicMock(),
        robot=robot, entry_to_slot_path=slot_path, record_id=1,
    )

    assert len(tasks) == 4
    assert tasks[0].task_type == "move" and tasks[0].destination == "entry" and tasks[0].seq == 1
    assert tasks[1].task_type == "lift" and tasks[1].seq == 2
    assert tasks[2].task_type == "move" and tasks[2].destination == "slot" and tasks[2].seq == 3
    assert tasks[3].task_type == "lower" and tasks[3].seq == 4
    db.add_all.assert_called_once_with(tasks)


@patch("services.path_service.find_path_without_conflict",
       side_effect=nx.NetworkXNoPath)
def test_plan_entry_tasks_raises_runtime_error_on_no_path(mock_find):
    """entry 경로가 없으면 RuntimeError를 발생시킨다."""
    db = MagicMock()
    db.query.return_value.filter.return_value.order_by.return_value.first.return_value = None

    with pytest.raises(RuntimeError, match="entry"):
        plan_entry_tasks(
            db=db, G=MagicMock(), r=MagicMock(),
            robot=MagicMock(id=1, robot_code="ROBOT-01"),
            entry_to_slot_path=[], record_id=1,
        )


# ── plan_exit_tasks ──────────────────────────────────────────────────────────

@patch("services.path_service.find_path_without_conflict")
def test_plan_exit_tasks_creates_four_tasks(mock_find):
    """출차 태스크 4개(move→slot, lift, move→exit, lower)가 순서대로 생성된다."""
    db = MagicMock()
    robot = MagicMock(id=1, robot_code="ROBOT-01")

    mock_record = MagicMock(id=1, slot_id=2)
    mock_slot   = MagicMock(id=2, apriltag_id=7)

    # ParkingRecord, ParkingSlot 순서로 조회 (.filter().first())
    db.query.return_value.filter.return_value.first.side_effect = [mock_record, mock_slot]
    # _get_robot_current_node (.filter().order_by().first())
    db.query.return_value.filter.return_value.order_by.return_value.first.return_value = None
    # _next_seq_start: 신규 record → max(seq)=NULL → 시작 1
    db.query.return_value.filter.return_value.scalar.return_value = None

    slot_path = [{"apriltag_id": 7}, {"apriltag_id": EXIT_NODE}]
    mock_find.return_value = (slot_path, 0.0)

    tasks = plan_exit_tasks(db=db, G=MagicMock(), r=MagicMock(), robot=robot, record_id=1)

    assert len(tasks) == 4
    assert tasks[0].task_type == "move" and tasks[0].destination == "slot" and tasks[0].seq == 1
    assert tasks[1].task_type == "lift" and tasks[1].seq == 2
    assert tasks[2].task_type == "move" and tasks[2].destination == "exit" and tasks[2].seq == 3
    assert tasks[3].task_type == "lower" and tasks[3].seq == 4
    db.add_all.assert_called_once_with(tasks)


def test_plan_exit_tasks_raises_when_record_not_found():
    """parking_record가 없으면 RuntimeError를 발생시킨다."""
    db = MagicMock()
    db.query.return_value.filter.return_value.first.return_value = None

    with pytest.raises(RuntimeError, match="parking_record"):
        plan_exit_tasks(
            db=db, G=MagicMock(), r=MagicMock(),
            robot=MagicMock(id=1, robot_code="ROBOT-01"),
            record_id=99,
        )


def test_plan_exit_tasks_raises_when_slot_not_found():
    """slot이 없으면 RuntimeError를 발생시킨다."""
    db = MagicMock()
    mock_record = MagicMock(id=1, slot_id=2)
    db.query.return_value.filter.return_value.first.side_effect = [mock_record, None]

    with pytest.raises(RuntimeError, match="슬롯"):
        plan_exit_tasks(
            db=db, G=MagicMock(), r=MagicMock(),
            robot=MagicMock(id=1, robot_code="ROBOT-01"),
            record_id=1,
        )


@patch("services.path_service.find_path_without_conflict",
       side_effect=nx.NetworkXNoPath)
def test_plan_exit_tasks_raises_runtime_error_on_no_path(mock_find):
    """경로가 없으면 RuntimeError를 발생시킨다."""
    db = MagicMock()
    mock_record = MagicMock(id=1, slot_id=2)
    mock_slot   = MagicMock(id=2, apriltag_id=7)

    db.query.return_value.filter.return_value.first.side_effect = [mock_record, mock_slot]
    db.query.return_value.filter.return_value.order_by.return_value.first.return_value = None

    with pytest.raises(RuntimeError, match="슬롯"):
        plan_exit_tasks(
            db=db, G=MagicMock(), r=MagicMock(),
            robot=MagicMock(id=1, robot_code="ROBOT-01"),
            record_id=1,
        )
