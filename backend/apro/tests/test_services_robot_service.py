"""services.robot_service 단위 테스트 (INFRA-295).

ORM relationship 은 MagicMock 으로 끊고 상태 분류 / 페어 무결성 로직을 검증한다.
"""
from unittest.mock import MagicMock

import pytest

from services import robot_service


def _stub_robot(id: int, code: str, status: str, pair=None, pair_id=None):
    r = MagicMock()
    r.id = id
    r.robot_code = code
    r.status = status
    r.pair = pair
    r.pair_id = pair_id
    return r


# ── 상태 분류 ────────────────────────────────────────────────────────────────


def test_is_idle_only_for_idle_status():
    assert robot_service.is_idle(_stub_robot(1, "r1", "idle")) is True
    assert robot_service.is_idle(_stub_robot(1, "r1", "moving")) is False


def test_is_busy_covers_busy_and_step_done():
    for s in ["moving", "lifting", "lowering", "moving_done", "lifting_done", "lowering_done"]:
        assert robot_service.is_busy(_stub_robot(1, "r1", s)) is True
    assert robot_service.is_busy(_stub_robot(1, "r1", "idle")) is False
    assert robot_service.is_busy(_stub_robot(1, "r1", "estop")) is False


def test_is_unavailable_covers_estop_and_offline():
    assert robot_service.is_unavailable(_stub_robot(1, "r1", "estop")) is True
    assert robot_service.is_unavailable(_stub_robot(1, "r1", "offline")) is True
    assert robot_service.is_unavailable(_stub_robot(1, "r1", "idle")) is False


# ── DB 조회 ──────────────────────────────────────────────────────────────────


def test_get_idle_robots_filters_idle_status():
    db = MagicMock()
    idle_a = _stub_robot(1, "r1", "idle")
    idle_b = _stub_robot(2, "r2", "idle")
    q = MagicMock()
    q.filter.return_value = q
    q.all.return_value = [idle_a, idle_b]
    db.query.return_value = q

    result = robot_service.get_idle_robots(db)
    assert result == [idle_a, idle_b]


def test_get_idle_robots_excludes_followers():
    """follower 로봇은 태스크 배정 후보에서 빠진다.

    SQLAlchemy 필터식(BinaryExpression) 은 동등 비교가 어려우므로
    filter() 호출 횟수와 식의 문자열 표현으로 검증한다.
    페어 follower 가 리더 명령으로만 움직이는 운영 정책을 회귀로 방어한다.
    """
    db = MagicMock()
    q = MagicMock()
    q.filter.return_value = q
    q.all.return_value = []
    db.query.return_value = q

    robot_service.get_idle_robots(db)

    assert q.filter.call_count == 2
    filter_exprs = [str(call.args[0]) for call in q.filter.call_args_list]
    assert any("status" in expr for expr in filter_exprs)
    assert any("robot_role" in expr for expr in filter_exprs)


# ── 페어 무결성 ─────────────────────────────────────────────────────────────


def test_get_pair_returns_relationship():
    partner = _stub_robot(2, "r2", "idle")
    robot = _stub_robot(1, "r1", "idle", pair=partner)
    assert robot_service.get_pair(robot) is partner


def test_is_pair_mutual_true_when_both_point_to_each_other():
    a = _stub_robot(1, "r1", "idle")
    b = _stub_robot(2, "r2", "idle", pair_id=1)
    a.pair = b
    a.pair_id = 2
    assert robot_service.is_pair_mutual(a) is True


def test_is_pair_mutual_false_when_partner_points_elsewhere():
    a = _stub_robot(1, "r1", "idle")
    b = _stub_robot(2, "r2", "idle", pair_id=99)  # b 가 a 를 가리키지 않음
    a.pair = b
    assert robot_service.is_pair_mutual(a) is False


def test_is_pair_mutual_false_when_no_partner():
    a = _stub_robot(1, "r1", "idle", pair=None)
    assert robot_service.is_pair_mutual(a) is False


def test_validate_all_pairs_skips_null_pair_id():
    db = MagicMock()
    unpaired = _stub_robot(1, "r1", "idle", pair=None, pair_id=None)
    db.query.return_value.all.return_value = [unpaired]
    assert robot_service.validate_all_pairs(db) == []


def test_validate_all_pairs_returns_only_broken_robots():
    db = MagicMock()
    # a ↔ b 정상, c 는 b 를 가리키지만 b 는 a 를 가리킴 → c 깨짐
    a = _stub_robot(1, "r1", "idle")
    b = _stub_robot(2, "r2", "idle", pair_id=1)
    c = _stub_robot(3, "r3", "idle", pair=b, pair_id=2)
    a.pair = b
    a.pair_id = 2
    b.pair = a
    db.query.return_value.all.return_value = [a, b, c]

    broken = robot_service.validate_all_pairs(db)
    assert broken == [c]


# ── 부팅 로깅 ────────────────────────────────────────────────────────────────


def test_log_pair_integrity_on_startup_logs_warning_for_broken(caplog):
    """깨진 페어가 있으면 WARNING 로그를 남긴다 (앱 부팅은 막지 않음)."""
    import logging

    db = MagicMock()
    broken_robot = _stub_robot(3, "r3", "idle", pair_id=2)
    broken_robot.pair = _stub_robot(2, "r2", "idle", pair_id=1)  # 본인 가리키지 않음
    db.query.return_value.all.return_value = [broken_robot]

    with caplog.at_level(logging.WARNING):
        robot_service.log_pair_integrity_on_startup(db)
    assert any("페어가 깨져" in rec.message for rec in caplog.records)


def test_log_pair_integrity_on_startup_info_when_all_healthy(caplog):
    import logging

    db = MagicMock()
    db.query.return_value.all.return_value = []

    with caplog.at_level(logging.INFO):
        robot_service.log_pair_integrity_on_startup(db)
    assert any("페어가 정상" in rec.message for rec in caplog.records)


# ── 상태별 그룹화 ────────────────────────────────────────────────────────────


def test_get_robots_by_status_groups_by_category():
    db = MagicMock()
    db.query.return_value.all.return_value = [
        _stub_robot(1, "r1", "idle"),
        _stub_robot(2, "r2", "moving"),
        _stub_robot(3, "r3", "estop"),
        _stub_robot(4, "r4", "lifting_done"),
        _stub_robot(5, "r5", "idle"),
    ]
    result = robot_service.get_robots_by_status(db)
    assert len(result["idle"]) == 2
    assert len(result["busy"]) == 2
    assert len(result["unavailable"]) == 1
