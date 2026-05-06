"""
Time-based Reservation 서비스.

Redis에 각 노드의 예약 정보를 저장하여 다중 로봇 간 경로 충돌을 방지한다.

키 구조:
  reservation:{node_id}  →  JSON 직렬화된 예약 리스트
  예약 원소: {"robot_id": str, "t_start": float, "t_end": float}

로봇이 이동 완료(task ack 'done') 신호를 보내면 release_path()를 호출해
해당 로봇의 예약을 일괄 해제한다.
"""

import json
from typing import Any

import redis


# 한 노드를 점유하는 최소 시간 여유 (초). 두 로봇의 예약 구간이 이 값 이내로
# 겹치면 충돌로 판정한다.
RESERVATION_BUFFER: float = 0.5

# Redis 키 prefix
_KEY_PREFIX = "reservation"


def _key(node_id: int) -> str:
    """노드 ID를 Redis 키 문자열로 변환한다."""
    return f"{_KEY_PREFIX}:{node_id}"


def _get_reservations(r: redis.Redis, node_id: int) -> list[dict[str, Any]]:
    """Redis에서 node_id의 현재 예약 목록을 읽어 반환한다. 없으면 빈 리스트."""
    raw = r.get(_key(node_id))
    return json.loads(raw) if raw else []


def _set_reservations(
    r: redis.Redis, node_id: int, reservations: list[dict[str, Any]]
) -> None:
    """예약 목록을 Redis에 저장한다."""
    r.set(_key(node_id), json.dumps(reservations))


def check_conflict(
    r: redis.Redis,
    node_id: int,
    robot_id: str,
    t_start: float,
    t_end: float,
) -> bool:
    """
    node_id를 robot_id가 [t_start, t_end] 구간에 점유하려 할 때
    다른 로봇의 예약과 충돌하는지 확인한다.

    반환값: True = 충돌 있음, False = 충돌 없음
    """
    return conflict_end_time(r, node_id, robot_id, t_start, t_end) is not None


def conflict_end_time(
    r: redis.Redis,
    node_id: int,
    robot_id: str,
    t_start: float,
    t_end: float,
) -> float | None:
    """
    node_id에서 robot_id가 [t_start, t_end] 구간에 점유할 때 충돌하는 예약의
    가장 늦은 종료 시각(t_end + BUFFER)을 반환한다.

    충돌이 없으면 None을 반환한다.
    find_path_without_conflict()의 스마트 점프에 사용한다.
    """
    latest: float | None = None

    for entry in _get_reservations(r, node_id):
        # 자신의 기존 예약은 충돌 판정에서 제외
        if entry["robot_id"] == robot_id:
            continue

        # 두 구간이 RESERVATION_BUFFER 이내로 겹치면 충돌로 판정
        overlap = t_start < entry["t_end"] + RESERVATION_BUFFER and \
                  t_end   > entry["t_start"] - RESERVATION_BUFFER
        if overlap:
            end = entry["t_end"] + RESERVATION_BUFFER
            if latest is None or end > latest:
                latest = end

    return latest


def reserve_path(
    r: redis.Redis,
    robot_id: str,
    path: list[dict[str, Any]],
    t_start: float,
    speed: float,
) -> None:
    """
    경로 전체에 대한 예약을 Redis에 등록한다.

    path   : serialize_path()가 반환한 {apriltag_id, pos_x, pos_y} 리스트
    t_start: 출발 시각 (Unix timestamp 또는 상대 초)
    speed  : 로봇 이동 속도 (단위/초). 노드 간 거리를 나누어 체류 시간을 계산한다.

    각 노드의 예상 도착 시각 = 이전 노드까지의 누적 이동 시간 + t_start.
    첫 번째 노드는 t_start에 즉시 점유한다.
    """
    import math

    t_arrive = t_start  # 현재 노드 도착 예상 시각

    for i, node in enumerate(path):
        node_id = node["apriltag_id"]

        if i < len(path) - 1:
            # 다음 노드까지의 유클리드 거리 계산
            nxt = path[i + 1]
            dist = math.sqrt(
                (nxt["pos_x"] - node["pos_x"]) ** 2
                + (nxt["pos_y"] - node["pos_y"]) ** 2
            )
            t_depart = t_arrive + dist / speed  # 현재 노드 출발 예상 시각
        else:
            # 마지막 노드는 충분히 긴 점유 시간을 부여한다
            t_depart = t_arrive + 60.0

        reservations = _get_reservations(r, node_id)
        reservations.append(
            {"robot_id": robot_id, "t_start": t_arrive, "t_end": t_depart}
        )
        _set_reservations(r, node_id, reservations)

        # 다음 노드 도착 시각 = 현재 노드 출발 시각
        t_arrive = t_depart


def release_path(
    r: redis.Redis,
    robot_id: str,
    path: list[dict[str, Any]],
) -> None:
    """
    경로 상 모든 노드에서 robot_id의 예약을 삭제한다.
    로봇이 task ack 'done' 신호를 보낼 때 호출한다.
    """
    for node in path:
        node_id = node["apriltag_id"]
        reservations = _get_reservations(r, node_id)
        # 해당 로봇 예약만 제거
        filtered = [e for e in reservations if e["robot_id"] != robot_id]

        if filtered:
            _set_reservations(r, node_id, filtered)
        else:
            # 예약이 하나도 없으면 키 자체를 삭제해 메모리를 절약
            r.delete(_key(node_id))
