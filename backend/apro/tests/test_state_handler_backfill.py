"""done ACK 누락 backfill 단위 테스트 (BE-S14P31A109-290).

VDA5050 state 의 1Hz lastAck 가 빠른 task 전환 사이의 중간 done ACK 를
놓치는 race 를 보정하는 _mark_task_done 의 backfill 분기를 검증한다.

테스트 전략:
  - SQLAlchemy 체인은 FakeQuery 로 추상화 — filter/order_by 는 self 반환.
  - 부작용 헬퍼(_apply_task_side_effects)와 standby 생성(_create_standby_task)
    은 spy 로 patch 해 backfill 로직 자체만 격리 검증.
  - _ack_order_matches 도 무조건 True 로 patch 해 ACK order 검증 분기를 제거.
"""
from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest


# ── FakeQuery ──────────────────────────────────────────────────────────────


class FakeQuery:
    """SQLAlchemy Query 체인 시뮬레이션. filter/order_by 는 self 반환."""

    def __init__(self, *, first=None, all_=None, count=0):
        self._first = first
        self._all = all_ if all_ is not None else []
        self._count = count

    def filter(self, *args, **kwargs):
        return self

    def order_by(self, *args, **kwargs):
        return self

    def first(self):
        return self._first

    def all(self):
        return self._all

    def count(self):
        return self._count


def _make_task(
    *,
    task_id: int,
    seq: int | None,
    task_type: str = "move",
    record_id: int | None = 100,
    status: str = "in_progress",
    robot_id: int = 1,
):
    """RobotTask 모형 — 속성만 set 한 MagicMock."""
    t = MagicMock()
    t.id = task_id
    t.robot_id = robot_id
    t.record_id = record_id
    t.seq = seq
    t.task_type = task_type
    t.status = status
    t.path = None
    t.destination = None
    t.order_id = "order-xxx"
    t.order_update_id = 0
    return t


def _make_db(*, trigger, backfill, pending_count=0, robot=None):
    """db.query 호출 순서대로 결과를 돌려주는 mock 세션.

    호출 순서 (_mark_task_done 본문 기준):
      1) db.query(RobotTask).filter(...).first()        → trigger task
      2) db.query(RobotTask).filter(...).order_by(...).all() → backfill 목록
      3) db.query(RobotTask).filter(...).count()        → pending_count
      4) (pending_count==0) db.query(Robot).filter(...).first() → robot 조회
    """
    db = MagicMock()
    db.query.side_effect = [
        FakeQuery(first=trigger),
        FakeQuery(all_=backfill),
        FakeQuery(count=pending_count),
        FakeQuery(first=robot),
    ]
    return db


@pytest.fixture
def patched_side_effects():
    """_apply_task_side_effects 와 _create_standby_task 를 spy 로 대체."""
    with patch("mqtt.state_handler._apply_task_side_effects", return_value=(None, None)) as side, \
         patch("mqtt.state_handler._create_standby_task", return_value=None) as standby, \
         patch("mqtt.state_handler._ack_order_matches", return_value=True):
        yield side, standby


# ── 본 테스트 ──────────────────────────────────────────────────────────────


def test_backfill_marks_earlier_in_progress_tasks_done(patched_side_effects):
    """trigger seq=4 done → 같은 batch 의 seq=1,2,3 in_progress 가 done 으로 전이."""
    from mqtt.state_handler import _mark_task_done

    side_spy, _ = patched_side_effects
    trigger = _make_task(task_id=14, seq=4, task_type="lower")
    prev1 = _make_task(task_id=11, seq=1, task_type="move")
    prev2 = _make_task(task_id=12, seq=2, task_type="lift")
    prev3 = _make_task(task_id=13, seq=3, task_type="move")

    db = _make_db(trigger=trigger, backfill=[prev1, prev2, prev3])
    app = MagicMock()

    _mark_task_done(db, app, robot_code="robot1", task_id=14)

    assert trigger.status == "done"
    assert all(t.status == "done" for t in (prev1, prev2, prev3))
    # backfill 한 task 의 completed_at 은 trigger 의 그것과 동일 timestamp
    assert prev1.completed_at == trigger.completed_at
    assert prev2.completed_at == trigger.completed_at
    assert prev3.completed_at == trigger.completed_at


def test_backfill_invokes_side_effects_per_task_in_seq_order(patched_side_effects):
    """backfill task 들이 seq 오름차순으로 _apply_task_side_effects 에 전달된다.

    trigger 의 부작용은 backfill 직후 마지막에 호출되어야 함.
    """
    from mqtt.state_handler import _mark_task_done

    side_spy, _ = patched_side_effects
    trigger = _make_task(task_id=14, seq=4, task_type="lower")
    prev1 = _make_task(task_id=11, seq=1, task_type="move")
    prev3 = _make_task(task_id=13, seq=3, task_type="move")

    db = _make_db(trigger=trigger, backfill=[prev1, prev3])
    app = MagicMock()

    _mark_task_done(db, app, robot_code="robot1", task_id=14)

    # 호출 순서: prev1 → prev3 → trigger
    called_tasks = [call.args[3] for call in side_spy.call_args_list]
    assert called_tasks == [prev1, prev3, trigger]


def test_backfill_skipped_when_record_id_is_none(patched_side_effects):
    """trigger 가 standby (record_id=None) 면 backfill 자체를 건너뛴다."""
    from mqtt.state_handler import _mark_task_done

    side_spy, _ = patched_side_effects
    trigger = _make_task(task_id=20, seq=1, task_type="move", record_id=None)

    # backfill 쿼리가 호출되지 않으므로 두 번째 FakeQuery 는 사용되지 않는다.
    # 그래도 안전하게 빈 리스트 제공.
    db = _make_db(trigger=trigger, backfill=[])
    app = MagicMock()

    _mark_task_done(db, app, robot_code="robot1", task_id=20)

    # trigger 의 side effect 만 호출됨 (총 1회)
    assert side_spy.call_count == 1
    assert side_spy.call_args.args[3] is trigger


def test_backfill_skipped_when_seq_is_none(patched_side_effects):
    """trigger.seq 가 NULL 이면 backfill 미수행 (방어적 가드)."""
    from mqtt.state_handler import _mark_task_done

    side_spy, _ = patched_side_effects
    trigger = _make_task(task_id=30, seq=None, task_type="move", record_id=100)

    db = _make_db(trigger=trigger, backfill=[])
    app = MagicMock()

    _mark_task_done(db, app, robot_code="robot1", task_id=30)

    assert side_spy.call_count == 1


def test_no_backfill_when_already_done_trigger(patched_side_effects):
    """이미 status='done' 인 trigger 면 중복 ACK 가드가 먼저 잡아 backfill 불가."""
    from mqtt.state_handler import _mark_task_done

    side_spy, _ = patched_side_effects
    trigger = _make_task(task_id=14, seq=4, task_type="lower", status="done")
    prev1 = _make_task(task_id=11, seq=1, task_type="move")

    db = _make_db(trigger=trigger, backfill=[prev1])
    app = MagicMock()

    result = _mark_task_done(db, app, robot_code="robot1", task_id=14)

    assert result is None  # 중복 ACK 는 early return
    assert side_spy.call_count == 0
    assert prev1.status == "in_progress"  # 그대로 유지


def test_backfill_logs_warning_per_task(patched_side_effects, caplog):
    """backfill 된 각 task 마다 WARNING 로그가 남는다 (보정 발생 가시화)."""
    import logging
    from mqtt.state_handler import _mark_task_done

    trigger = _make_task(task_id=14, seq=4, task_type="lower")
    prev1 = _make_task(task_id=11, seq=1, task_type="move")
    prev2 = _make_task(task_id=13, seq=3, task_type="move")

    db = _make_db(trigger=trigger, backfill=[prev1, prev2])
    app = MagicMock()

    with caplog.at_level(logging.WARNING, logger="mqtt.state_handler"):
        _mark_task_done(db, app, robot_code="robot1", task_id=14)

    backfill_logs = [r for r in caplog.records if "backfill" in r.message]
    assert len(backfill_logs) == 2
    # task_id 두 개 모두 로그에 등장
    joined = " ".join(r.message for r in backfill_logs)
    assert "task_id=11" in joined
    assert "task_id=13" in joined


def test_backfill_robot_slot_emit_propagated_from_side_effects(patched_side_effects):
    """backfill 한 task 가 반환한 robot/slot_emit 이 호출자에게 그대로 합쳐진다.

    예: backfill 한 move 가 robot 반환, trigger 가 None 반환 시 robot 보존.
    """
    from mqtt.state_handler import _mark_task_done

    side_spy, _ = patched_side_effects

    robot_obj = MagicMock(name="robot_returned_by_move")
    slot_emit_val = (5, "P2-1", "occupied", 100)

    # prev1(move)→(robot, None), prev3(move)→(None, slot_emit), trigger(lower)→(None, None)
    side_spy.side_effect = [
        (robot_obj, None),
        (None, slot_emit_val),
        (None, None),
    ]

    trigger = _make_task(task_id=14, seq=4, task_type="lower")
    prev1 = _make_task(task_id=11, seq=1, task_type="move")
    prev3 = _make_task(task_id=13, seq=3, task_type="move")

    # pending=0 이라 standby 분기 진입 → 4번째 db.query(Robot) 필요
    db = _make_db(
        trigger=trigger, backfill=[prev1, prev3],
        pending_count=0, robot=robot_obj,
    )
    app = MagicMock()

    result = _mark_task_done(db, app, robot_code="robot1", task_id=14)

    # slot_emit 이 반환 dict 에 그대로 전달돼야 한다
    assert result is not None
    assert result["slot_emit"] == slot_emit_val
