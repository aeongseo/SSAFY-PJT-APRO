"""주차 기록 라우터 단위 테스트 (INFRA-280).

대상:
  - routers.record.list_records
  - routers.record.get_record
"""
from datetime import datetime, timezone
from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException

from routers.record import get_record, list_records


def _make_record(
    id: int = 1,
    license_plate: str = "12가3456",
    slot_id: int | None = None,
    entry_status: str = "confirmed",
    parking_status: str = "parked",
    entry_time: datetime | None = None,
    exit_time: datetime | None = None,
):
    rec = MagicMock()
    rec.id = id
    rec.license_plate = license_plate
    rec.slot_id = slot_id
    rec.entry_status = entry_status
    rec.parking_status = parking_status
    rec.entry_time = entry_time or datetime(2026, 5, 13, 9, 0, tzinfo=timezone.utc)
    rec.exit_time = exit_time
    return rec


def _list_query_stub(rows, total=None):
    """outerjoin + filter + count + order_by + offset + limit + all 체이닝 stub."""
    q = MagicMock()
    q.outerjoin.return_value = q
    q.filter.return_value = q
    q.count.return_value = total if total is not None else len(rows)
    q.order_by.return_value = q
    q.offset.return_value = q
    q.limit.return_value = q
    q.all.return_value = rows
    return q


# ── list_records ─────────────────────────────────────────────────────────────


def test_list_records_returns_items_with_slot_code():
    db = MagicMock()
    # rows 는 (ParkingRecord, slot_code) tuple 형태
    rows = [(_make_record(1, slot_id=5), "A-01")]
    db.query.return_value = _list_query_stub(rows, total=1)

    resp = list_records(
        status=None, date_from=None, date_to=None,
        license_plate=None, page=1, size=20, db=db,
    )
    assert resp.total == 1
    assert resp.items[0].record_id == 1
    assert resp.items[0].slot_code == "A-01"


def test_list_records_paginates_offset_limit():
    db = MagicMock()
    stub = _list_query_stub([], total=100)
    db.query.return_value = stub

    list_records(
        status=None, date_from=None, date_to=None,
        license_plate=None, page=3, size=20, db=db,
    )
    stub.offset.assert_called_once_with(40)  # (3-1)*20
    stub.limit.assert_called_once_with(20)


def test_list_records_applies_status_filter():
    db = MagicMock()
    stub = _list_query_stub([])
    db.query.return_value = stub
    list_records(
        status="parked", date_from=None, date_to=None,
        license_plate=None, page=1, size=20, db=db,
    )
    # outerjoin 1 + status filter 1 = 최소 1번 filter 호출
    assert stub.filter.call_count >= 1


def test_list_records_applies_license_plate_ilike():
    db = MagicMock()
    stub = _list_query_stub([])
    db.query.return_value = stub
    list_records(
        status=None, date_from=None, date_to=None,
        license_plate="12가", page=1, size=20, db=db,
    )
    assert stub.filter.call_count >= 1


# ── get_record ───────────────────────────────────────────────────────────────


def test_get_record_404_when_missing():
    db = MagicMock()
    db.query.return_value.filter.return_value.first.return_value = None
    with pytest.raises(HTTPException) as exc:
        get_record(record_id=999, db=db)
    assert exc.value.status_code == 404


def test_get_record_handles_no_slot():
    """slot_id 가 None 이면 slot_code 도 None — rejected/unassigned 케이스."""
    db = MagicMock()
    rec = _make_record(slot_id=None, entry_status="rejected", parking_status="unassigned")
    # record 조회
    rec_chain = MagicMock()
    rec_chain.filter.return_value.first.return_value = rec
    # tasks 조회
    tasks_chain = MagicMock()
    tasks_chain.filter.return_value.order_by.return_value.all.return_value = []
    db.query.side_effect = [rec_chain, tasks_chain]

    resp = get_record(record_id=1, db=db)
    assert resp.slot_id is None
    assert resp.slot_code is None
    assert resp.entry_status == "rejected"
    assert resp.tasks == []


def test_get_record_includes_tasks_with_extended_fields():
    """1-4 응답 tasks[] 에 robot_id, destination, started_at, completed_at 포함."""
    db = MagicMock()
    rec = _make_record(slot_id=5)

    task = MagicMock()
    task.id = 10
    task.robot_id = 1
    task.task_type = "move"
    task.destination = "slot"
    task.seq = 1
    task.status = "done"
    task.started_at = datetime(2026, 5, 13, 9, 1, tzinfo=timezone.utc)
    task.completed_at = datetime(2026, 5, 13, 9, 5, tzinfo=timezone.utc)

    rec_chain = MagicMock()
    rec_chain.filter.return_value.first.return_value = rec
    slot_chain = MagicMock()
    slot_obj = MagicMock()
    slot_obj.slot_code = "A-01"
    slot_chain.filter.return_value.first.return_value = slot_obj
    tasks_chain = MagicMock()
    tasks_chain.filter.return_value.order_by.return_value.all.return_value = [task]
    db.query.side_effect = [rec_chain, slot_chain, tasks_chain]

    resp = get_record(record_id=1, db=db)
    assert resp.slot_code == "A-01"
    assert len(resp.tasks) == 1
    assert resp.tasks[0].task_id == 10
    assert resp.tasks[0].robot_id == 1
    assert resp.tasks[0].destination == "slot"
    assert resp.tasks[0].started_at is not None
    assert resp.tasks[0].completed_at is not None
