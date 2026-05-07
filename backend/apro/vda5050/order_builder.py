"""
serialize_path() 결과를 VDA5050 order 메시지의 nodes[], edges[]로 변환하는 함수 모음.

입력 형태 (serialize_path 반환값):
  [{"apriltag_id": int, "pos_x": float, "pos_y": float}, ...]

출력 형태:
  nodes: [VDA5050NodeDict, ...]  — sequenceId 1, 3, 5, ...
  edges: [VDA5050EdgeDict, ...]  — sequenceId 2, 4, 6, ...
"""

from typing import TypedDict

MAP_ID = "apro_map"


# ── 타입 정의 ────────────────────────────────────────────────────────────────

class NodePosition(TypedDict):
    x: float
    y: float
    theta: None          # MVP에서는 방향각을 서버가 지정하지 않음
    mapId: str


class VDA5050Node(TypedDict):
    nodeId: str          # AprilTag ID를 문자열로 변환 ("42")
    sequenceId: int      # 홀수: 1, 3, 5, ...
    released: bool
    nodePosition: NodePosition
    actions: list        # MVP에서는 항상 빈 리스트


class VDA5050Edge(TypedDict):
    edgeId: str          # "{startNodeId}_{endNodeId}" 형식
    sequenceId: int      # 짝수: 2, 4, 6, ...
    released: bool
    startNodeId: str
    endNodeId: str
    maxSpeed: None       # MVP에서는 속도 제한 없음
    actions: list


# ── 변환 함수 ────────────────────────────────────────────────────────────────

def build_nodes(serialized_path: list[dict]) -> list[VDA5050Node]:
    """
    serialize_path() 결과를 VDA5050 nodes[] 로 변환한다.

    VDA5050 DAG 규칙: 노드의 sequenceId는 1부터 시작해 2씩 증가한다 (1, 3, 5, …).
    경로의 i번째 노드 → sequenceId = 2*i + 1

    Args:
        serialized_path: [{"apriltag_id": int, "pos_x": float, "pos_y": float}, ...]

    Returns:
        VDA5050 Node 딕셔너리 리스트
    """
    nodes: list[VDA5050Node] = []

    for i, waypoint in enumerate(serialized_path):
        node: VDA5050Node = {
            "nodeId": str(waypoint["apriltag_id"]),
            # 노드 sequenceId는 홀수: 1, 3, 5, ...
            "sequenceId": 2 * i + 1,
            # MVP에서는 모든 노드를 즉시 진입 가능(released=True)으로 발행한다.
            # 다중 로봇 충돌 방지는 서버의 시간 기반 예약(Redis)이 담당하므로
            # VDA5050 horizon 메커니즘(released=False)은 사용하지 않는다.
            "released": True,
            "nodePosition": {
                "x": waypoint["pos_x"],
                "y": waypoint["pos_y"],
                "theta": None,
                "mapId": MAP_ID,
            },
            "actions": [],
        }
        nodes.append(node)

    return nodes


def build_edges(serialized_path: list[dict]) -> list[VDA5050Edge]:
    """
    serialize_path() 결과를 VDA5050 edges[] 로 변환한다.

    엣지는 인접한 두 노드 사이를 연결한다.
    n개의 노드가 있으면 n-1개의 엣지가 생성된다.

    VDA5050 DAG 규칙: 엣지의 sequenceId는 2부터 시작해 2씩 증가한다 (2, 4, 6, …).
    i번째 엣지 (node[i] → node[i+1]) → sequenceId = 2*(i+1)

    Args:
        serialized_path: [{"apriltag_id": int, "pos_x": float, "pos_y": float}, ...]

    Returns:
        VDA5050 Edge 딕셔너리 리스트. 노드가 1개 이하이면 빈 리스트.
    """
    edges: list[VDA5050Edge] = []

    for i in range(len(serialized_path) - 1):
        start_id = str(serialized_path[i]["apriltag_id"])
        end_id   = str(serialized_path[i + 1]["apriltag_id"])

        edge: VDA5050Edge = {
            "edgeId": f"{start_id}_{end_id}",
            # 엣지 sequenceId는 짝수: 2, 4, 6, ...
            "sequenceId": 2 * (i + 1),
            "released": True,
            "startNodeId": start_id,
            "endNodeId": end_id,
            "maxSpeed": None,
            "actions": [],
        }
        edges.append(edge)

    return edges


def build_nodes_and_edges(
    serialized_path: list[dict],
) -> tuple[list[VDA5050Node], list[VDA5050Edge]]:
    """
    serialize_path() 결과를 VDA5050 nodes[], edges[] 쌍으로 한 번에 변환한다.

    DAG sequenceId 배치 예시 (노드 3개인 경우):
      node(seq=1) → edge(seq=2) → node(seq=3) → edge(seq=4) → node(seq=5)

    Args:
        serialized_path: serialize_path() 반환값

    Returns:
        (nodes, edges) 튜플
    """
    return build_nodes(serialized_path), build_edges(serialized_path)
