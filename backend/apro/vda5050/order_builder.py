"""
serialize_path() 결과를 VDA5050 order 메시지의 nodes[], edges[]로 변환하는 함수 모음.

입력 형태 (serialize_path 반환값):
  [{"apriltag_id": int, "pos_x": float, "pos_y": float}, ...]

출력 형태:
  nodes: [VDA5050NodeDict, ...]  — sequenceId 1, 3, 5, ...
  edges: [VDA5050EdgeDict, ...]  — sequenceId 2, 4, 6, ...

orderId / orderUpdateId 생성 규칙:
  - orderId      : UUID v4. 새로운 이동 지시(task)마다 새로 발급한다.
                   동일한 task를 경로 수정 없이 재전송하는 경우에도 orderId는 유지된다.
  - orderUpdateId: 같은 orderId 내에서 경로가 수정될 때마다 1씩 증가하는 정수.
                   최초 발급 시 항상 0. MVP에서는 경로를 수정하지 않으므로 항상 0.
  - headerId     : 로봇 1대당 독립적으로 단조 증가하는 정수.
                   프로세스 재시작 시 0으로 초기화해도 무방하다 (로봇이 더 작은 값을 받으면
                   구버전 메시지로 간주해 무시하므로, 재시작 후 첫 메시지는 항상 수리된다).
"""

import uuid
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


class VDA5050ActionParameter(TypedDict):
    """VDA5050 액션 파라미터 — key/value 쌍으로 액션별 세부 옵션을 전달한다."""
    key: str
    value: str


class VDA5050Action(TypedDict):
    """
    VDA5050 edge/node에 첨부하는 액션 구조체.

    actionId      : 액션 인스턴스를 고유하게 식별하는 UUID 문자열
    actionType    : 로봇이 실행할 동작 이름 (예: "setMotionMode")
    blockingType  : 액션이 다음 이동을 블로킹하는 방식
                    - "HARD"  : 액션이 완료될 때까지 이동 중단
                    - "SOFT"  : 이동과 병렬 실행
                    - "NONE"  : 블로킹 없음
    actionParameters: 액션에 필요한 파라미터 리스트 (없으면 빈 리스트)
    """
    actionId: str
    actionType: str
    blockingType: str
    actionParameters: list[VDA5050ActionParameter]


class VDA5050Edge(TypedDict):
    edgeId: str          # "{startNodeId}_{endNodeId}" 형식
    sequenceId: int      # 짝수: 2, 4, 6, ...
    released: bool
    startNodeId: str
    endNodeId: str
    maxSpeed: None       # MVP에서는 속도 제한 없음
    actions: list[VDA5050Action]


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

        # 첫 번째 edge에만 setMotionMode 액션을 추가한다.
        # 로봇이 경로를 시작하기 전에 후진(reverse) 모드로 전환해야 하기 때문이다.
        # blockingType=HARD: 모드 전환이 완료될 때까지 이동을 중단한다.
        if i == 0:
            actions: list[VDA5050Action] = [
                {
                    # UUID v4로 액션 인스턴스를 고유하게 식별한다
                    "actionId": str(uuid.uuid4()),
                    "actionType": "setMotionMode",
                    # HARD: 액션 완료 전까지 다음 이동 지시를 받지 않는다
                    "blockingType": "HARD",
                    "actionParameters": [
                        {"key": "mode", "value": "reverse"},
                    ],
                }
            ]
        else:
            actions = []

        edge: VDA5050Edge = {
            "edgeId": f"{start_id}_{end_id}",
            # 엣지 sequenceId는 짝수: 2, 4, 6, ...
            "sequenceId": 2 * (i + 1),
            "released": True,
            "startNodeId": start_id,
            "endNodeId": end_id,
            "maxSpeed": None,
            "actions": actions,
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


# ── ID 생성 함수 ─────────────────────────────────────────────────────────────

def new_order_id() -> str:
    """
    새로운 이동 지시마다 고유한 orderId(UUID v4)를 발급한다.

    규칙:
    - robot_task 1건 = order 1건 = orderId 1개
    - 같은 task를 재전송해도 orderId는 변경하지 않는다
      (재전송 여부는 orderUpdateId로 구분)
    - UUID v4는 랜덤 생성이므로 충돌 확률이 사실상 0이다
    """
    return str(uuid.uuid4())


def next_header_id(current: int) -> int:
    """
    headerId를 1 증가시킨다. 로봇 1대당 독립적으로 관리한다.

    규칙:
    - 프로세스 기동 시 0에서 시작한다
    - 메시지를 발행할 때마다 호출해 단조 증가를 보장한다
    - 오버플로 방지를 위해 2^31 - 1 초과 시 0으로 리셋한다
      (로봇은 headerId가 급격히 감소하면 재시작으로 간주한다)

    Args:
        current: 직전에 사용한 headerId

    Returns:
        다음에 사용할 headerId
    """
    MAX_HEADER_ID = 2**31 - 1
    return 0 if current >= MAX_HEADER_ID else current + 1
