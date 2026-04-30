from typing import Any

import networkx as nx
import redis

from services.reservation import check_conflict, reserve_path


# 충돌 발생 시 대기 후 재시도하는 최대 횟수
MAX_RETRY: int = 5

# 한 번 재시도할 때마다 대기할 시간 (초)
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


def find_path_with_reservation(
    G: nx.Graph,
    r: redis.Redis,
    robot_id: str,
    start: int,
    end: int,
    t_start: float,
    speed: float,
) -> list[dict[str, Any]]:
    """
    충돌 회피를 포함한 경로 탐색 함수.

    1. Dijkstra로 최단 경로를 계산한다.
    2. 경로 상 각 노드의 예상 점유 시간을 계산하여 Redis 예약과 충돌하는지 검사한다.
    3. 충돌이 없으면 예약을 등록하고 직렬화된 경로를 반환한다.
    4. 충돌이 있으면 출발 시각을 WAIT_STEP만큼 미뤄 재시도한다 (최대 MAX_RETRY회).
    5. MAX_RETRY 초과 시 RuntimeError를 발생시킨다.

    반환값: serialize_path() 포맷의 딕셔너리 리스트
    """
    import math

    node_ids = find_path(G, start, end)
    serialized = serialize_path(G, node_ids)

    for attempt in range(MAX_RETRY):
        # 현재 시도의 출발 시각 (대기할수록 뒤로 밀림)
        t_current = t_start + attempt * WAIT_STEP

        # 각 노드의 예상 도착·출발 시각을 계산하며 충돌 여부 확인
        conflict_found = False
        t_arrive = t_current

        for i, node in enumerate(serialized):
            node_id = node["apriltag_id"]

            if i < len(serialized) - 1:
                nxt = serialized[i + 1]
                dist = math.sqrt(
                    (nxt["pos_x"] - node["pos_x"]) ** 2
                    + (nxt["pos_y"] - node["pos_y"]) ** 2
                )
                t_depart = t_arrive + dist / speed
            else:
                # 마지막 노드는 reserve_path와 동일하게 60초 점유
                t_depart = t_arrive + 60.0

            if check_conflict(r, node_id, robot_id, t_arrive, t_depart):
                # 충돌이 발생한 노드가 있으면 대기 후 전체 경로를 재검사
                conflict_found = True
                break

            t_arrive = t_depart

        if not conflict_found:
            # 충돌이 없으므로 예약을 확정하고 경로 반환
            reserve_path(r, robot_id, serialized, t_current, speed)
            return serialized

    raise RuntimeError(
        f"로봇 {robot_id}: {MAX_RETRY}회 재시도 후에도 충돌 없는 경로를 찾지 못했습니다."
    )
