"""GET /api/v1/robots/{robot_id}/history 라우터 단위 테스트.

대상: routers.robot.get_robot_history.

DB 의존성은 MagicMock 으로 끊고, 라우터 본문의 분기·매핑·필터 적용만 검증한다.
"""
from datetime import datetime, timezone
from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException

from routers.robot import get_robot_history


def _make_log_row(ts: datetime, status: str, task_id=None):
    """RobotStatusLog row 흉내. ORM 인스턴스 대신 속성만 채운다."""
    row = MagicMock()
    row.time = ts
    row.status = status
    row.task_id = task_id
    return row


# ── 1) robot 존재 안 함 → 404 ─────────────────────────────────────────────────

def test_history_returns_404_when_robot_missing():
    db = MagicMock()
    # robot 존재 체크 쿼리: first() → None
    db.query.return_value.filter.return_value.first.return_value = None

    with pytest.raises(HTTPException) as exc:
        get_robot_history(robot_id=999, from_=None, to=None, limit=100, db=db)
    assert exc.value.status_code == 404


# ── 2) 정상 응답 ──────────────────────────────────────────────────────────────

def test_history_returns_items_in_time_order():
    db = MagicMock()

    # robot 존재 체크 → tuple-like row
    robot_exists_query = MagicMock()
    robot_exists_query.filter.return_value.first.return_value = (1,)

    # RobotStatusLog 쿼리 — chain: filter → order_by → limit → all
    rows = [
        _make_log_row(datetime(2026, 1, 1, 0, 0, tzinfo=timezone.utc), "idle"),
        _make_log_row(datetime(2026, 1, 1, 0, 5, tzinfo=timezone.utc), "moving", task_id=3),
        _make_log_row(datetime(2026, 1, 1, 0, 10, tzinfo=timezone.utc), "moving_done", task_id=3),
    ]
    log_query = MagicMock()
    log_query.filter.return_value = log_query  # 추가 filter 도 같은 객체 반환
    log_query.order_by.return_value = log_query
    log_query.limit.return_value = log_query
    log_query.all.return_value = rows

    # db.query 가 두 번 호출됨: robot 존재 체크, log 조회
    db.query.side_effect = [robot_exists_query, log_query]

    response = get_robot_history(robot_id=1, from_=None, to=None, limit=100, db=db)

    assert response.robot_id == 1
    assert len(response.items) == 3
    assert response.items[0].status == "idle"
    assert response.items[1].status == "moving"
    assert response.items[1].task_id == 3
    # limit 이 호출됐는지
    log_query.limit.assert_called_once_with(100)


# ── 3) from/to 필터 ───────────────────────────────────────────────────────────

def test_history_applies_from_to_filters():
    db = MagicMock()
    robot_exists_query = MagicMock()
    robot_exists_query.filter.return_value.first.return_value = (1,)

    log_query = MagicMock()
    log_query.filter.return_value = log_query
    log_query.order_by.return_value = log_query
    log_query.limit.return_value = log_query
    log_query.all.return_value = []

    db.query.side_effect = [robot_exists_query, log_query]

    from_ = datetime(2026, 1, 1, tzinfo=timezone.utc)
    to = datetime(2026, 1, 2, tzinfo=timezone.utc)

    get_robot_history(robot_id=1, from_=from_, to=to, limit=50, db=db)

    # filter 가 최소 3번 호출됨 (robot_id, from, to)
    # robot_id 필터 1회 + from/to 각 1회 = 총 3회
    assert log_query.filter.call_count >= 3
    log_query.limit.assert_called_once_with(50)


# ── 4) limit 기본값 ───────────────────────────────────────────────────────────

def test_history_default_limit_is_100():
    """엔드포인트 시그니처 기본값 검증."""
    import inspect

    sig = inspect.signature(get_robot_history)
    limit_param = sig.parameters["limit"]
    # Query(100, ...) 의 default 는 FastAPI Param 객체이므로 .default 접근
    assert limit_param.default.default == 100
