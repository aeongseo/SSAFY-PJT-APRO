import math
from typing import Any

import networkx as nx
import redis

from services.reservation import check_conflict


# 충돌 발생 시 대기 후 재시도하는 최대 횟수
MAX_RETRY: int = 5

# 한 번 재시도할 때마다 t_start를 미루는 시간 (초)
WAIT_STEP: float = 1.0


def find_path(G: nx.Graph, start: int, end: int) -> list[int]:
    """
    Dijkstra 알고리즘으로 start → end 최단 경로를 탐색한다.

    - 엣지 가중치(weight)를 기준으로 최소 비용 경로를 반환한다.
    - 점유 슬롯은 builder.py의 _apply_penalties()에서 가중치에
      OCCUPIED_SLOT_PENALTY가 더해져 있으므로 우회 경로가 자연스럽게 선택된다.

    반환값: 노드 ID 정수 리스트 (출발 포함, 도착 포함)
    예외:
      - ValueError: start 또는 end가 그래프에 없는 노드일 때
      - nx.NetworkXNoPath: 두 노드 사이 경로가 존재하지 않을 때
    """
    # 존재하지 않는 노드 ID 요청 시 즉시 실패
    if start not in G.nodes:
        raise ValueError(f"출발 노드 {start}가 그래프에 존재하지 않습니다.")
    if end not in G.nodes:
        raise ValueError(f"도착 노드 {end}가 그래프에 존재하지 않습니다.")

    # weight="weight" 로 엣지의 가중치 속성을 사용
    return nx.dijkstra_path(G, source=start, target=end, weight="weight")


def serialize_path(G: nx.Graph, node_ids: list[int]) -> list[dict[str, Any]]:
    """
    노드 ID 리스트를 robot_task.path JSONB 포맷으로 변환한다.

    반환 포맷 (리스트 원소):
      {"apriltag_id": int, "pos_x": float, "pos_y": float}
    """
    return [
        {
            "apriltag_id": node_id,
            "pos_x": G.nodes[node_id]["pos_x"],
            "pos_y": G.nodes[node_id]["pos_y"],
        }
        for node_id in node_ids
    ]


def check_path_conflict(
    r: redis.Redis,
    robot_id: str,
    serialized: list[dict[str, Any]],
    t_start: float,
    speed: float,
) -> bool:
    """
    직렬화된 경로 전체를 순회하며 다른 로봇의 예약과 충돌하는지 확인한다.

    각 노드의 예상 도착 시각(t_arrive)과 출발 시각(t_depart)을 계산해
    check_conflict()에 전달한다.

    - 노드 간 이동 시간 = 유클리드 거리 / speed
    - 마지막 노드는 60초 점유로 고정 (주차 완료 대기 시간)

    반환값: True = 충돌 있음, False = 충돌 없음
    """
    t_arrive = t_start

    for i, node in enumerate(serialized):
        node_id = node["apriltag_id"]

        if i < len(serialized) - 1:
            # 현재 노드 → 다음 노드까지의 유클리드 거리로 이동 시간 계산
            nxt = serialized[i + 1]
            dist = math.sqrt(
                (nxt["pos_x"] - node["pos_x"]) ** 2
                + (nxt["pos_y"] - node["pos_y"]) ** 2
            )
            t_depart = t_arrive + dist / speed
        else:
            # 마지막 노드(목적지)는 60초 점유로 고정
            t_depart = t_arrive + 60.0

        if check_conflict(r, node_id, robot_id, t_arrive, t_depart):
            return True  # 충돌 발생

        t_arrive = t_depart

    return False  # 충돌 없음


def find_path_without_conflict(
    G: nx.Graph,
    r: redis.Redis,
    robot_id: str,
    start: int,
    end: int,
    t_start: float,
    speed: float,
) -> tuple[list[dict[str, Any]], float]:
    """
    충돌 없는 경로를 탐색하고, 실제 출발 시각(t_confirmed)을 함께 반환한다.

    [변경 이유]
    기존에는 경로 계산과 동시에 reserve_path()를 호출했으나,
    서버가 경로를 계산하는 시각과 로봇이 실제로 이동을 시작하는 시각이 다르다.
    (MQTT 전송 지연 + 로봇 수신 처리 시간)
    예약을 이 시점에 등록하면 실제 점유 시간과 어긋나 충돌 판정이 부정확해진다.

    [해결 방법]
    이 함수는 충돌 여부 확인만 수행하고, reserve_path() 호출은 하지 않는다.
    실제 예약 등록은 로봇이 MQTT task/ack → received를 보내는 시점에
    MQTT 핸들러에서 reserve_path()를 호출한다.

    반환값:
      - serialized  : serialize_path() 포맷의 경로 리스트
      - t_confirmed : 충돌 없이 확정된 출발 시각 (MQTT received 수신 시 reserve_path에 전달)

    예외:
      - ValueError         : 유효하지 않은 노드 ID
      - nx.NetworkXNoPath  : 경로 없음
      - RuntimeError       : MAX_RETRY 초과 후에도 충돌 해소 불가
    """
    node_ids = find_path(G, start, end)
    serialized = serialize_path(G, node_ids)

    for attempt in range(MAX_RETRY):
        # 재시도할수록 출발 시각을 WAIT_STEP씩 뒤로 밀어 다른 로봇과 시간 간격을 확보
        t_current = t_start + attempt * WAIT_STEP

        if not check_path_conflict(r, robot_id, serialized, t_current, speed):
            # 충돌 없음 → 경로와 확정 출발 시각 반환 (예약은 등록하지 않음)
            return serialized, t_current

    raise RuntimeError(
        f"로봇 {robot_id}: {MAX_RETRY}회 재시도 후에도 충돌 없는 경로를 찾지 못했습니다."
    )
