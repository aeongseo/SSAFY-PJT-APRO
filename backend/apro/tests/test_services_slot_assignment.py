"""services.slot_assignment.assign_best_slot 단위 테스트 (INFRA-295).

graph / redis / pathfinder 는 mock 으로 끊고 분기·비용 계산만 검증한다.
"""
from unittest.mock import MagicMock

import pytest

from services import slot_assignment


def _stub_slot(id: int, apriltag_id: int):
    s = MagicMock()
    s.id = id
    s.apriltag_id = apriltag_id
    return s


def _stub_query(rows):
    q = MagicMock()
    q.filter.return_value = q
    q.with_for_update.return_value = q
    q.all.return_value = rows
    return q


def test_assign_best_slot_raises_when_no_available_slots():
    db = MagicMock()
    db.query.return_value = _stub_query([])
    with pytest.raises(RuntimeError):
        slot_assignment.assign_best_slot(
            db=db, G=MagicMock(), r=MagicMock(), robot_code="R",
        )


def test_assign_best_slot_skips_pathfinding_failures(monkeypatch):
    """find_path_without_conflict 가 예외 던지는 슬롯은 skip."""
    db = MagicMock()
    slot_a = _stub_slot(1, 100)
    slot_b = _stub_slot(2, 200)
    db.query.return_value = _stub_query([slot_a, slot_b])

    call_results = iter([Exception("no path"), ([{"apriltag_id": 200}], 1.0)])

    def fake_find_path(*args, **kwargs):
        result = next(call_results)
        if isinstance(result, Exception):
            raise result
        return result

    monkeypatch.setattr(slot_assignment, "find_path_without_conflict", fake_find_path)

    chosen, path = slot_assignment.assign_best_slot(
        db=db, G=MagicMock(), r=MagicMock(), robot_code="R",
    )
    assert chosen is slot_b   # slot_a 는 예외 → skip
    assert path == [{"apriltag_id": 200}]


def test_assign_best_slot_picks_lowest_cost(monkeypatch):
    """cost = t_confirmed*10 + len(path) 가 최소인 슬롯 선택."""
    db = MagicMock()
    slot_far = _stub_slot(1, 100)
    slot_near = _stub_slot(2, 200)
    db.query.return_value = _stub_query([slot_far, slot_near])

    # slot_far  : t_confirmed=5, path_len=3 → cost=53
    # slot_near : t_confirmed=0, path_len=10 → cost=10  ← chosen
    results = {
        100: ([{"apriltag_id": 100}] * 3, 5.0),
        200: ([{"apriltag_id": 200}] * 10, 0.0),
    }

    def fake_find_path(G, r, robot_code, entry, dest, t_start, speed):
        return results[dest]

    monkeypatch.setattr(slot_assignment, "find_path_without_conflict", fake_find_path)

    chosen, path = slot_assignment.assign_best_slot(
        db=db, G=MagicMock(), r=MagicMock(), robot_code="R",
    )
    assert chosen is slot_near
    assert len(path) == 10


def test_assign_best_slot_all_pathfinding_fails_raises(monkeypatch):
    db = MagicMock()
    db.query.return_value = _stub_query([_stub_slot(1, 100), _stub_slot(2, 200)])

    monkeypatch.setattr(
        slot_assignment,
        "find_path_without_conflict",
        MagicMock(side_effect=RuntimeError("nope")),
    )

    with pytest.raises(RuntimeError):
        slot_assignment.assign_best_slot(
            db=db, G=MagicMock(), r=MagicMock(), robot_code="R",
        )
