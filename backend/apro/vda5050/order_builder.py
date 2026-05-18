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


# ── 헬퍼 함수 ────────────────────────────────────────────────────────────────

def direction_vector(p1: dict, p2: dict) -> tuple[float, float]:
    """두 웨이포인트 사이의 방향 벡터를 반환한다."""
    return (p2["pos_x"] - p1["pos_x"], p2["pos_y"] - p1["pos_y"])


def is_same_direction(v1: tuple[float, float], v2: tuple[float, float]) -> bool:
    """외적이 0에 가까우면 두 벡터가 같은 방향(직진)으로 판단한다."""
    cross = v1[0] * v2[1] - v1[1] * v2[0]
    return abs(cross) < 1e-6


def find_first_turn_index(serialized_path: list[dict]) -> int:
    """
    경로에서 첫 번째 회전이 발생하는 edge 인덱스를 반환한다.

    node[i] → node[i+1] 방향과 node[i+1] → node[i+2] 방향을 비교해
    꺾이는 지점을 찾는다. 반환값 i는 '회전이 끝나는 edge'의 인덱스이며,
    forward(또는 그 반대) 모드 전환 액션은 edge[i+1]에 삽입한다.

    직선 경로처럼 회전이 없으면 -1을 반환한다 (시작 모드 외 추가 액션 없음).

    외부 호출처: services/path_service.determine_start_motion_mode() —
    직전 done 태스크 경로의 회전 유무 판정에 재사용한다.
    """
    for i in range(len(serialized_path) - 2):
        v1 = direction_vector(serialized_path[i],     serialized_path[i + 1])
        v2 = direction_vector(serialized_path[i + 1], serialized_path[i + 2])
        if not is_same_direction(v1, v2):
            return i
    return -1


def _make_motion_mode_action(mode: str) -> VDA5050Action:
    """setMotionMode 액션 딕셔너리를 생성한다."""
    return {
        "actionId": str(uuid.uuid4()),
        "actionType": "setMotionMode",
        "blockingType": "HARD",
        "actionParameters": [{"key": "mode", "value": mode}],
    }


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


def build_edges(
    serialized_path: list[dict],
    start_motion_mode: str = "reverse",
) -> list[VDA5050Edge]:
    """
    serialize_path() 결과를 VDA5050 edges[] 로 변환한다.

    엣지는 인접한 두 노드 사이를 연결한다.
    n개의 노드가 있으면 n-1개의 엣지가 생성된다.

    VDA5050 DAG 규칙: 엣지의 sequenceId는 2부터 시작해 2씩 증가한다 (2, 4, 6, …).
    i번째 엣지 (node[i] → node[i+1]) → sequenceId = 2*(i+1)

    setMotionMode 액션 삽입 규칙:
      - edge[0]              : start_motion_mode (시작 모드 진입)
      - edge[first_turn + 1] : forward (단, start_motion_mode == "reverse" 일 때만 삽입)
      - 회전이 없는 직선 경로 : 시작 모드만 삽입
      - 나머지 모든 edge     : actions: []

    회전 직후 액션의 의미:
      "회전 후에는 forward 모드로 복원" 이 기본 규칙이다.
      - start=reverse + 회전 → 회전 직후 forward 전환 (실제 모드 변경 발생)
      - start=forward + 회전 → 이미 forward 이므로 추가 액션 없음 (forward → 회전 → forward)
      - start=reverse + 직선 → forward 로 복원할 기회가 없음 → 경로가 reverse 로 종료
        (이 경우 다음 태스크는 forward 로 시작해 invariant 를 회복한다)

    Args:
        serialized_path  : [{"apriltag_id": int, "pos_x": float, "pos_y": float}, ...]
        start_motion_mode: "reverse" | "forward". 첫 edge에 삽입할 setMotionMode 값.
                           기본값은 "reverse" (운영 시작 시 가정).

    Returns:
        VDA5050 Edge 딕셔너리 리스트. 노드가 1개 이하이면 빈 리스트.
    """
    edges: list[VDA5050Edge] = []

    # 첫 번째 회전 edge 인덱스 — 회전 직후 forward 복원 위치(+1) 계산에 사용
    first_turn_idx = find_first_turn_index(serialized_path)
    needs_post_turn_forward = (
        first_turn_idx != -1 and start_motion_mode == "reverse"
    )

    for i in range(len(serialized_path) - 1):
        start_id = str(serialized_path[i]["apriltag_id"])
        end_id   = str(serialized_path[i + 1]["apriltag_id"])

        actions: list[VDA5050Action] = []

        if i == 0:
            # 첫 번째 edge: 시작 모드 진입
            actions.append(_make_motion_mode_action(start_motion_mode))
        elif needs_post_turn_forward and i == first_turn_idx + 1:
            # 첫 회전 직후 edge: forward 로 복원 (reverse 출발인 경우에만)
            actions.append(_make_motion_mode_action("forward"))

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
    start_motion_mode: str = "reverse",
) -> tuple[list[VDA5050Node], list[VDA5050Edge]]:
    """
    serialize_path() 결과를 VDA5050 nodes[], edges[] 쌍으로 한 번에 변환한다.

    DAG sequenceId 배치 예시 (노드 3개인 경우):
      node(seq=1) → edge(seq=2) → node(seq=3) → edge(seq=4) → node(seq=5)

    Args:
        serialized_path  : serialize_path() 반환값
        start_motion_mode: edges 첫 액션에 삽입할 setMotionMode 값. build_edges 참고.

    Returns:
        (nodes, edges) 튜플
    """
    return build_nodes(serialized_path), build_edges(serialized_path, start_motion_mode)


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
