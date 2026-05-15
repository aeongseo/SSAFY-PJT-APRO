"""services.reservation 단위 테스트 (INFRA-295).

Redis 는 fakeredis 대신 단순 인메모리 stub 으로 끊는다 — get/set/delete 만 쓰므로
의존성 추가 없이 작은 클래스로 충분.
"""
from __future__ import annotations

import json

import pytest

from services import reservation


class _FakeRedis:
    """get / set / delete 만 지원하는 최소 redis stub."""

    def __init__(self) -> None:
        self.store: dict[str, str] = {}

    def get(self, key: str) -> str | None:
        return self.store.get(key)

    def set(self, key: str, value: str) -> None:
        self.store[key] = value

    def delete(self, key: str) -> None:
        self.store.pop(key, None)


@pytest.fixture
def r() -> _FakeRedis:
    return _FakeRedis()


# ── 키 빌더 ──────────────────────────────────────────────────────────────────


def test_key_format():
    assert reservation._key(7) == "reservation:7"


# ── 빈 상태 동작 ─────────────────────────────────────────────────────────────


def test_get_reservations_empty(r):
    assert reservation._get_reservations(r, 1) == []


def test_check_conflict_returns_false_when_no_reservations(r):
    assert reservation.check_conflict(r, node_id=1, robot_id="R", t_start=0, t_end=10) is False


def test_conflict_end_time_returns_none_when_no_reservations(r):
    assert reservation.conflict_end_time(r, 1, "R", 0, 10) is None


# ── 충돌 판정 ────────────────────────────────────────────────────────────────


def test_check_conflict_ignores_self(r):
    """자신의 기존 예약은 충돌 판정에서 제외 (같은 로봇이 재계산 시 자기 자신과 충돌하면 안 됨)."""
    r.set(
        reservation._key(1),
        json.dumps([{"robot_id": "R", "t_start": 0.0, "t_end": 5.0}]),
    )
    assert reservation.check_conflict(r, 1, "R", t_start=0, t_end=5) is False


def test_check_conflict_detects_overlap_with_other_robot(r):
    r.set(
        reservation._key(1),
        json.dumps([{"robot_id": "OTHER", "t_start": 1.0, "t_end": 4.0}]),
    )
    assert reservation.check_conflict(r, 1, "R", t_start=2, t_end=6) is True


def test_conflict_end_time_returns_latest_buffered_end(r):
    """겹치는 다른 예약의 t_end + BUFFER 중 가장 늦은 값 반환."""
    r.set(
        reservation._key(1),
        json.dumps([
            {"robot_id": "A", "t_start": 0.0, "t_end": 3.0},   # end+buffer = 3.5
            {"robot_id": "B", "t_start": 2.0, "t_end": 5.0},   # end+buffer = 5.5  ← latest
            {"robot_id": "C", "t_start": 100.0, "t_end": 110.0},  # 미겹침
        ]),
    )
    assert reservation.conflict_end_time(r, 1, "R", t_start=1, t_end=4) == pytest.approx(5.5)


def test_check_conflict_within_buffer_window(r):
    """RESERVATION_BUFFER(0.5초) 이내로 끼인 예약도 충돌로 판정."""
    r.set(
        reservation._key(1),
        json.dumps([{"robot_id": "A", "t_start": 0.0, "t_end": 5.0}]),
    )
    # 5.0 + 0.5 = 5.5 까지 충돌 — t_start=5.2 는 buffer 안
    assert reservation.check_conflict(r, 1, "R", t_start=5.2, t_end=6.0) is True
    # buffer 밖
    assert reservation.check_conflict(r, 1, "R", t_start=5.6, t_end=6.5) is False


# ── reserve_path ─────────────────────────────────────────────────────────────


def test_reserve_path_writes_per_node_entries(r):
    """경로 노드마다 reservation 추가. t_arrive 누적 + 마지막 노드 +60초 점유."""
    path = [
        {"apriltag_id": 10, "pos_x": 0.0, "pos_y": 0.0},
        {"apriltag_id": 11, "pos_x": 3.0, "pos_y": 4.0},   # 거리 5
        {"apriltag_id": 12, "pos_x": 6.0, "pos_y": 8.0},   # 거리 5
    ]
    reservation.reserve_path(r, robot_id="R", path=path, t_start=0.0, speed=5.0)

    # node 10: t_start=0, depart=0+5/5=1 → [0, 1]
    n10 = json.loads(r.get(reservation._key(10)))
    assert n10 == [{"robot_id": "R", "t_start": 0.0, "t_end": 1.0}]
    # node 11: t_arrive=1, depart=1+1=2 → [1, 2]
    n11 = json.loads(r.get(reservation._key(11)))
    assert n11 == [{"robot_id": "R", "t_start": 1.0, "t_end": 2.0}]
    # node 12 (마지막): t_arrive=2, depart=2+60=62
    n12 = json.loads(r.get(reservation._key(12)))
    assert n12 == [{"robot_id": "R", "t_start": 2.0, "t_end": 62.0}]


def test_reserve_path_appends_to_existing(r):
    """기존 예약이 있는 노드에 새 예약은 append (덮어쓰기 X)."""
    r.set(
        reservation._key(10),
        json.dumps([{"robot_id": "OLD", "t_start": -10.0, "t_end": -5.0}]),
    )
    path = [
        {"apriltag_id": 10, "pos_x": 0.0, "pos_y": 0.0},
        {"apriltag_id": 11, "pos_x": 3.0, "pos_y": 4.0},
    ]
    reservation.reserve_path(r, "R", path, t_start=0.0, speed=5.0)

    n10 = json.loads(r.get(reservation._key(10)))
    assert len(n10) == 2
    assert n10[0]["robot_id"] == "OLD"
    assert n10[1]["robot_id"] == "R"


# ── release_path ─────────────────────────────────────────────────────────────


def test_release_path_removes_only_target_robot(r):
    r.set(
        reservation._key(10),
        json.dumps([
            {"robot_id": "R", "t_start": 0.0, "t_end": 1.0},
            {"robot_id": "OTHER", "t_start": 2.0, "t_end": 3.0},
        ]),
    )
    reservation.release_path(r, "R", [{"apriltag_id": 10, "pos_x": 0, "pos_y": 0}])
    remaining = json.loads(r.get(reservation._key(10)))
    assert remaining == [{"robot_id": "OTHER", "t_start": 2.0, "t_end": 3.0}]


def test_release_path_deletes_key_when_empty(r):
    """예약 0개로 떨어지면 키 자체 삭제 (메모리 절약)."""
    r.set(
        reservation._key(10),
        json.dumps([{"robot_id": "R", "t_start": 0.0, "t_end": 1.0}]),
    )
    reservation.release_path(r, "R", [{"apriltag_id": 10, "pos_x": 0, "pos_y": 0}])
    assert r.get(reservation._key(10)) is None
