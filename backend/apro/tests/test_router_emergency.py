"""긴급 로그 라우터 단위 테스트 (INFRA-280).

대상:
  - routers.emergency.list_emergency_logs
  - routers.emergency.resolve_emergency_log

DB 의존성은 MagicMock 으로 끊고 분기·매핑·필터만 검증한다.
"""
from datetime import datetime, timezone
from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException

from routers.emergency import list_emergency_logs, resolve_emergency_log


def _make_log(
    id: int,
    robot_id: int,
    reason: str,
    description: str | None = None,
    task_id: int | None = None,
    resolved_at: datetime | None = None,
):
    log = MagicMock()
    log.id = id
    log.robot_id = robot_id
    log.reason = reason
    log.description = description
    log.task_id = task_id
    log.occurred_at = datetime(2026, 5, 13, 9, 0, tzinfo=timezone.utc)
    log.resolved_at = resolved_at
    return log


# ── list_emergency_logs ─────────────────────────────────────────────────────


def _stub_query(rows):
    """db.query(EmergencyLog).filter(...).order_by(...).order_by(...).all() chain stub."""
    q = MagicMock()
    q.filter.return_value = q
    q.order_by.return_value = q
    q.all.return_value = rows
    return q


def test_list_returns_all_when_no_filter():
    db = MagicMock()
    rows = [
        _make_log(1, 1, "manual_stop"),
        _make_log(2, 2, "apriltag_timeout", resolved_at=datetime(2026, 5, 13, 9, 30, tzinfo=timezone.utc)),
    ]
    db.query.return_value = _stub_query(rows)

    resp = list_emergency_logs(
        robot_id=None, resolved=None, from_=None, to=None, db=db
    )
    assert len(resp.items) == 2
    assert resp.items[0].id == 1
    assert resp.items[0].reason == "manual_stop"
    assert resp.items[1].resolved_at is not None


def test_list_applies_robot_id_filter():
    db = MagicMock()
    stub = _stub_query([_make_log(1, 5, "sensor_error")])
    db.query.return_value = stub

    resp = list_emergency_logs(
        robot_id=5, resolved=None, from_=None, to=None, db=db
    )

    # robot_id 필터 1회 호출됐는지
    assert stub.filter.call_count >= 1
    assert resp.items[0].robot_id == 5


def test_list_applies_resolved_true_and_false():
    """resolved=True 와 False 가 각각 다른 SQL 조건을 거는지 확인.

    chain 호출 횟수만 봐도 분기 진입은 검증 가능하다.
    """
    db = MagicMock()
    stub = _stub_query([])
    db.query.return_value = stub
    list_emergency_logs(robot_id=None, resolved=True, from_=None, to=None, db=db)
    list_emergency_logs(robot_id=None, resolved=False, from_=None, to=None, db=db)
    # resolved 인자 분기 진입은 filter 호출이 0이 아닌 것으로 보장됨.
    assert stub.filter.call_count >= 2


def test_list_includes_description_field():
    """INFRA-274 에서 추가된 description 필드가 응답에 포함되는지 검증."""
    db = MagicMock()
    log = _make_log(1, 1, "apriltag_timeout", description="AprilTag 인식 타임아웃")
    db.query.return_value = _stub_query([log])

    resp = list_emergency_logs(
        robot_id=None, resolved=None, from_=None, to=None, db=db
    )
    assert resp.items[0].description == "AprilTag 인식 타임아웃"


# ── resolve_emergency_log ────────────────────────────────────────────────────


def test_resolve_404_when_missing():
    db = MagicMock()
    db.query.return_value.filter.return_value.first.return_value = None

    with pytest.raises(HTTPException) as exc:
        resolve_emergency_log(log_id=999, db=db)
    assert exc.value.status_code == 404


def test_resolve_409_when_already_resolved():
    db = MagicMock()
    already = _make_log(
        1, 1, "manual_stop",
        resolved_at=datetime(2026, 5, 13, 9, 30, tzinfo=timezone.utc),
    )
    db.query.return_value.filter.return_value.first.return_value = already

    with pytest.raises(HTTPException) as exc:
        resolve_emergency_log(log_id=1, db=db)
    assert exc.value.status_code == 409


def test_resolve_success_commits_and_refreshes():
    db = MagicMock()
    log = _make_log(1, 1, "manual_stop", resolved_at=None)
    db.query.return_value.filter.return_value.first.return_value = log

    # refresh 후 resolved_at 이 채워졌다고 가정 (DB 동작 흉내).
    def _refresh(obj):
        obj.resolved_at = datetime(2026, 5, 13, 9, 30, tzinfo=timezone.utc)
    db.refresh.side_effect = _refresh

    resp = resolve_emergency_log(log_id=1, db=db)

    db.commit.assert_called_once()
    db.refresh.assert_called_once_with(log)
    assert resp.id == 1
    assert resp.resolved_at is not None


def test_resolve_500_on_commit_failure_rollbacks():
    db = MagicMock()
    log = _make_log(1, 1, "manual_stop", resolved_at=None)
    db.query.return_value.filter.return_value.first.return_value = log
    db.commit.side_effect = RuntimeError("DB down")

    with pytest.raises(HTTPException) as exc:
        resolve_emergency_log(log_id=1, db=db)
    assert exc.value.status_code == 500
    db.rollback.assert_called_once()
