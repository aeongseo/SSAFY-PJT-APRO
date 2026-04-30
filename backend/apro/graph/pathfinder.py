from typing import Any

import networkx as nx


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
