"""
VDA5050 order 메시지의 Pydantic 모델 정의 및 직렬화.

계층 구조:
  VDA5050Order
    ├── header 필드 (headerId, timestamp, version, manufacturer, serialNumber)
    ├── orderId, orderUpdateId
    ├── 프로젝트 확장 필드 (taskId, taskType, destination, seq)
    ├── nodes: list[VDA5050NodeModel]
    │     └── nodePosition: NodePositionModel
    └── edges: list[VDA5050EdgeModel]
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Literal, Optional

from pydantic import BaseModel, Field, field_validator, model_validator


# ── 상수 ─────────────────────────────────────────────────────────────────────

MANUFACTURER: str = "apro"
PROTOCOL_VERSION: str = "2.0.0"
MAP_ID: str = "apro_map"

# 허용되는 로봇 일련번호 패턴: robot1, robot2, ...
SERIAL_NUMBER_PREFIX: str = "robot"


# ── 하위 모델 ─────────────────────────────────────────────────────────────────

class NodePositionModel(BaseModel):
    x: float
    y: float
    # MVP에서는 서버가 방향각을 지정하지 않는다
    theta: Optional[float] = None
    mapId: str = MAP_ID

    model_config = {"frozen": True}


class VDA5050NodeModel(BaseModel):
    nodeId: str
    # 홀수 sequenceId (1, 3, 5, ...)만 허용
    sequenceId: int = Field(ge=1)
    released: bool
    nodePosition: NodePositionModel
    actions: list = Field(default_factory=list)

    model_config = {"frozen": True}

    @field_validator("nodeId")
    @classmethod
    def node_id_must_be_numeric_string(cls, v: str) -> str:
        """nodeId는 AprilTag ID를 문자열로 변환한 값이므로 숫자여야 한다."""
        if not v.isdigit():
            raise ValueError(f"nodeId는 숫자 문자열이어야 합니다. 받은 값: '{v}'")
        return v

    @field_validator("sequenceId")
    @classmethod
    def sequence_id_must_be_odd(cls, v: int) -> int:
        """VDA5050 규칙: 노드의 sequenceId는 반드시 홀수여야 한다."""
        if v % 2 == 0:
            raise ValueError(f"노드 sequenceId는 홀수여야 합니다. 받은 값: {v}")
        return v


class VDA5050EdgeModel(BaseModel):
    edgeId: str
    # 짝수 sequenceId (2, 4, 6, ...)만 허용
    sequenceId: int = Field(ge=2)
    released: bool
    startNodeId: str
    endNodeId: str
    maxSpeed: Optional[float] = None
    actions: list = Field(default_factory=list)

    model_config = {"frozen": True}

    @field_validator("sequenceId")
    @classmethod
    def sequence_id_must_be_even(cls, v: int) -> int:
        """VDA5050 규칙: 엣지의 sequenceId는 반드시 짝수여야 한다."""
        if v % 2 != 0:
            raise ValueError(f"엣지 sequenceId는 짝수여야 합니다. 받은 값: {v}")
        return v


# ── 최상위 Order 모델 ─────────────────────────────────────────────────────────

class VDA5050Order(BaseModel):
    # VDA5050 공통 헤더
    headerId: int = Field(ge=0)
    timestamp: str
    version: Literal["2.0.0"] = PROTOCOL_VERSION
    manufacturer: Literal["apro"] = MANUFACTURER
    serialNumber: str

    # order 전용 필드
    orderId: str
    # MVP에서는 경로를 중간 수정하지 않으므로 항상 0
    orderUpdateId: int = Field(ge=0, default=0)

    # 프로젝트 확장 필드 (VDA5050 미정의, 로봇 측 task 처리에 필요)
    taskId: int
    taskType: Literal["move", "lift", "lower"]
    destination: Optional[Literal["entry", "slot", "exit"]] = None
    seq: int = Field(ge=1)

    # 경로 본문
    nodes: list[VDA5050NodeModel] = Field(min_length=1)
    edges: list[VDA5050EdgeModel]

    @field_validator("serialNumber")
    @classmethod
    def serial_number_must_match_pattern(cls, v: str) -> str:
        """serialNumber는 'robot' + 숫자 형식이어야 한다. 예: robot1, robot2"""
        suffix = v.removeprefix(SERIAL_NUMBER_PREFIX)
        if not suffix.isdigit():
            raise ValueError(
                f"serialNumber는 '{SERIAL_NUMBER_PREFIX}<숫자>' 형식이어야 합니다. 받은 값: '{v}'"
            )
        return v

    @field_validator("timestamp")
    @classmethod
    def timestamp_must_be_iso8601(cls, v: str) -> str:
        """timestamp는 ISO 8601 형식이어야 한다."""
        try:
            datetime.fromisoformat(v.replace("Z", "+00:00"))
        except ValueError:
            raise ValueError(f"timestamp는 ISO 8601 형식이어야 합니다. 받은 값: '{v}'")
        return v

    @model_validator(mode="after")
    def validate_dag_structure(self) -> VDA5050Order:
        """
        nodes와 edges가 올바른 DAG를 형성하는지 검증한다.

        규칙:
        1. 엣지 수는 노드 수 - 1이어야 한다.
        2. 각 엣지의 startNodeId는 앞 노드의 nodeId, endNodeId는 뒷 노드의 nodeId여야 한다.
        3. nodes/edges의 sequenceId가 교대로 증가해야 한다.
        """
        nodes = self.nodes
        edges = self.edges

        if len(edges) != len(nodes) - 1:
            raise ValueError(
                f"엣지 수({len(edges)})는 노드 수({len(nodes)}) - 1이어야 합니다."
            )

        for i, edge in enumerate(edges):
            expected_start = nodes[i].nodeId
            expected_end   = nodes[i + 1].nodeId
            if edge.startNodeId != expected_start or edge.endNodeId != expected_end:
                raise ValueError(
                    f"edge[{i}]의 startNodeId/endNodeId가 인접 노드와 일치하지 않습니다. "
                    f"기대: {expected_start}→{expected_end}, "
                    f"실제: {edge.startNodeId}→{edge.endNodeId}"
                )

        return self

    def to_mqtt_payload(self) -> str:
        """
        MQTT 발행용 JSON 문자열로 직렬화한다.
        None 값은 제외하지 않고 포함시킨다 (로봇 측에서 명시적으로 null을 기대).
        """
        return self.model_dump_json()


# ── 팩토리 함수 ───────────────────────────────────────────────────────────────

def build_order(
    *,
    serial_number: str,
    order_id: str,
    header_id: int,
    task_id: int,
    task_type: Literal["move", "lift", "lower"],
    seq: int,
    serialized_path: list[dict],
    destination: Optional[Literal["entry", "slot", "exit"]] = None,
    order_update_id: int = 0,
    start_motion_mode: str = "reverse",
) -> VDA5050Order:
    """
    serialize_path() 결과를 받아 유효성이 검증된 VDA5050Order를 반환한다.

    내부적으로 order_builder의 build_nodes_and_edges()를 호출해
    nodes[], edges[] 변환을 수행한 뒤 Pydantic 모델로 래핑한다.

    Args:
        serial_number   : 로봇 일련번호 (예: "robot1")
        order_id        : new_order_id()로 발급한 UUID 문자열
        header_id       : next_header_id()로 생성한 단조 증가 정수
        task_id         : DB의 robot_task.id
        task_type       : "move" | "lift" | "lower"
        seq             : 전체 태스크 중 이 태스크의 순서
        serialized_path : serialize_path() 반환값
        destination     : "entry" | "slot" | "exit" (move일 때만, 나머지는 None)
        order_update_id : 경로 수정 횟수 (MVP에서는 항상 0)
        start_motion_mode: edges 첫 액션의 setMotionMode 값 ("reverse" | "forward").
                           직전 태스크 이력에서 결정한 값을 전달한다. 기본 "reverse".

    Returns:
        유효성 검증이 완료된 VDA5050Order 인스턴스

    Raises:
        pydantic.ValidationError: 입력값이 스키마를 위반하는 경우
    """
    from vda5050.order_builder import build_nodes_and_edges

    nodes, edges = build_nodes_and_edges(serialized_path, start_motion_mode)

    return VDA5050Order(
        headerId=header_id,
        timestamp=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z",
        serialNumber=serial_number,
        orderId=order_id,
        orderUpdateId=order_update_id,
        taskId=task_id,
        taskType=task_type,
        destination=destination,
        seq=seq,
        nodes=[VDA5050NodeModel(**n) for n in nodes],
        edges=[VDA5050EdgeModel(**e) for e in edges],
    )
