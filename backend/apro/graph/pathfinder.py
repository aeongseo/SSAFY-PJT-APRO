import math
from typing import Any

import networkx as nx
import redis

from services.reservation import conflict_end_time


# 충돌 발생 시 재시도하는 최대 횟수
# 스마트 점프(충돌 종료 시각으로 직접 이동)를 사용하므로 실제 반복 횟수는 훨씬 적다
MAX_RETRY: int = 10


def find_path(G: nx.Graph, start: int, end: int) -> list[int]:
    """
    Dijkstra 알고리즘으로 start → end 최단 경로를 탐색한다.

    - 엣지 가중치(weight)를 기준으로 최소 비용 경로를 반환한다.
    - 점유 슬롯은 builder.py 의 _block_occupied_slots() 에서 슬롯↔슬롯 엣지만
      제거된다. 다른 슬롯을 관통하는 경로는 자연스럽게 우회되지만, 점유 슬롯
      자체는 통로(aisle) 엣지로 여전히 도달 가능 — retrieval 로봇이 lift 하러
      진입해야 하므로.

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

    [예약 등록을 하지 않는 이유]
    서버가 경로를 계산하는 시각과 로봇이 실제로 이동을 시작하는 시각이 다르다.
    (MQTT 전송 지연 + 로봇 수신 처리 시간)
    실제 예약 등록은 로봇이 MQTT task/ack → received 를 보내는 시점에
    MQTT 핸들러에서 reserve_path()를 호출한다.

    [스마트 점프 방식]
    1초씩 증가하는 기존 방식 대신, 충돌이 감지되면 해당 예약이 끝나는 시각으로
    t_current를 직접 점프시킨다. 60초 주차 점유처럼 긴 예약과의 충돌도
    보통 3~5회 안에 해소된다.

    반환값:
      - serialized  : serialize_path() 포맷의 경로 리스트
      - t_confirmed : 충돌 없이 확정된 출발 시각

    예외:
      - ValueError         : 유효하지 않은 노드 ID
      - nx.NetworkXNoPath  : 경로 없음
      - RuntimeError       : MAX_RETRY 초과 후에도 충돌 해소 불가
    """
    node_ids   = find_path(G, start, end)
    serialized = serialize_path(G, node_ids)

    t_current = t_start

    for attempt in range(MAX_RETRY):
        conflict       = False
        required_next: float | None = None
        t              = t_current

        for i, node in enumerate(serialized):
            node_id = node["apriltag_id"]

            if i < len(serialized) - 1:
                nxt  = serialized[i + 1]
                dist = math.sqrt(
                    (nxt["pos_x"] - node["pos_x"]) ** 2
                    + (nxt["pos_y"] - node["pos_y"]) ** 2
                )
                t_dep = t + dist / speed
            else:
                t_dep = t + 60.0

            # 이 노드에서 충돌하는 예약의 종료 시각을 가져온다
            end_t = conflict_end_time(r, node_id, robot_id, t, t_dep)
            if end_t is not None:
                conflict = True
                # 역산: 이 노드에 도달하는 t_current의 최솟값
                # t_arrive = t_current + offset → required = end_t - offset
                offset   = t - t_current
                required = end_t - offset
                if required_next is None or required > required_next:
                    required_next = required

            t = t_dep  # 충돌 여부와 관계없이 계속 다음 노드 타이밍 계산

        if not conflict:
            return serialized, t_current

        # 가장 늦게 끝나는 충돌 시각으로 직접 점프
        t_current = required_next  # type: ignore[assignment]

    raise RuntimeError(
        f"로봇 {robot_id}: {MAX_RETRY}회 재시도 후에도 충돌 없는 경로를 찾지 못했습니다."
    )
