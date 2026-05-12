"""VDA5050 v2.0.0 + APRO 확장 필드 dataclass.

MQTT API 명세 (S14P31A109-118) 토픽 4종:
  8-1 state            (Rpi → 서버)  QoS=1 Retain=True
  8-2 order            (서버 → Rpi)  QoS=1 Retain=False
  8-3 instantAction    (서버 → Rpi)  QoS=2 Retain=False
  8-4 connection       (Rpi → 서버)  QoS=1 Retain=True (LWT)
"""
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import List, Optional


# ─────────────────────────── Enums ───────────────────────────

class ConnectionState(str, Enum):
    ONLINE = "ONLINE"
    OFFLINE = "OFFLINE"
    CONNECTIONBROKEN = "CONNECTIONBROKEN"


class RobotStatus(str, Enum):
    IDLE = "idle"
    MOVING = "moving"
    LIFTING = "lifting"
    ESTOP = "estop"


class AckType(str, Enum):
    RECEIVED = "received"
    DONE = "done"


class TaskType(str, Enum):
    MOVE = "move"
    LIFT = "lift"
    LOWER = "lower"


class Destination(str, Enum):
    SLOT = "slot"
    ENTRY = "entry"
    EXIT = "exit"


class ErrorType(str, Enum):
    SENSOR_ERROR = "sensor_error"
    PAIR_DISCONNECTED = "pair_disconnected"
    ALIGNMENT_FAILED = "alignment_failed"
    APRILTAG_TIMEOUT = "apriltag_timeout"
    PATH_DEVIATION = "path_deviation"
    MANUAL_STOP = "manual_stop"


class ErrorLevel(str, Enum):
    WARNING = "WARNING"
    FATAL = "FATAL"


class ActionType(str, Enum):
    SET_MOTION_MODE = "setMotionMode"
    START_PAUSE = "startPause"
    STOP_PAUSE = "stopPause"


class MotionMode(str, Enum):
    FORWARD = "forward"
    REVERSE = "reverse"


# ─────────────────────────── Header (공통) ───────────────────────────

VDA5050_VERSION = "2.0.0"
MANUFACTURER = "apro"


def utc_iso_now() -> str:
    """UTC ISO 8601 with Z suffix (예: '2026-05-12T11:30:00.000Z')."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.") + \
        f"{datetime.now(timezone.utc).microsecond // 1000:03d}Z"


# ─────────────────────────── 8-4 connection ───────────────────────────

def build_connection_payload(robot_code: str, header_id: int,
                             state: ConnectionState) -> dict:
    return {
        "headerId": header_id,
        "timestamp": utc_iso_now(),
        "version": VDA5050_VERSION,
        "manufacturer": MANUFACTURER,
        "serialNumber": robot_code,
        "connectionState": state.value,
    }


# ─────────────────────────── 8-1 state ───────────────────────────

@dataclass
class AgvPosition:
    x: float = 0.0
    y: float = 0.0
    theta: float = 0.0
    mapId: str = ""
    positionInitialized: bool = False


@dataclass
class LastAck:
    taskId: int
    ackType: AckType
    timestamp: str


@dataclass
class NodeState:
    nodeId: str
    sequenceId: int
    released: bool = True


@dataclass
class EdgeState:
    edgeId: str
    sequenceId: int
    released: bool = True


@dataclass
class ErrorReference:
    referenceKey: str
    referenceValue: str


@dataclass
class StateError:
    errorType: ErrorType
    errorLevel: ErrorLevel
    errorDescription: Optional[str] = None
    errorReferences: List[ErrorReference] = field(default_factory=list)


def build_state_payload(robot_code: str, header_id: int,
                        position: AgvPosition,
                        driving: bool, paused: bool,
                        robot_status: RobotStatus,
                        current_task_id: Optional[int] = None,
                        last_ack: Optional[LastAck] = None,
                        errors: Optional[List[StateError]] = None,
                        node_states: Optional[List[NodeState]] = None,
                        edge_states: Optional[List[EdgeState]] = None) -> dict:
    return {
        "headerId": header_id,
        "timestamp": utc_iso_now(),
        "version": VDA5050_VERSION,
        "manufacturer": MANUFACTURER,
        "serialNumber": robot_code,

        "agvPosition": {
            "x": position.x,
            "y": position.y,
            "theta": position.theta,
            "mapId": position.mapId,
            "positionInitialized": position.positionInitialized,
        },

        "driving": driving,
        "paused": paused,
        "robotStatus": robot_status.value,
        "currentTaskId": current_task_id,

        "lastAck": None if last_ack is None else {
            "taskId": last_ack.taskId,
            "ackType": last_ack.ackType.value,
            "timestamp": last_ack.timestamp,
        },

        "errors": [
            {
                "errorType": e.errorType.value,
                "errorLevel": e.errorLevel.value,
                **({"errorDescription": e.errorDescription}
                   if e.errorDescription else {}),
                **({"errorReferences": [
                    {"referenceKey": r.referenceKey,
                     "referenceValue": r.referenceValue}
                    for r in e.errorReferences]} if e.errorReferences else {}),
            }
            for e in (errors or [])
        ],

        "nodeStates": [
            {"nodeId": n.nodeId, "sequenceId": n.sequenceId,
             "released": n.released}
            for n in (node_states or [])
        ],
        "edgeStates": [
            {"edgeId": e.edgeId, "sequenceId": e.sequenceId,
             "released": e.released}
            for e in (edge_states or [])
        ],
    }


# ─────────────────────────── 8-2 order (parsing) ───────────────────────────

@dataclass
class OrderNodePosition:
    x: float
    y: float
    theta: Optional[float]
    mapId: str


@dataclass
class OrderNode:
    nodeId: str
    sequenceId: int
    released: bool
    nodePosition: OrderNodePosition


@dataclass
class OrderEdgeAction:
    actionId: str
    actionType: ActionType
    blockingType: str
    actionParameters: List[dict] = field(default_factory=list)

    def get_param(self, key: str) -> Optional[str]:
        for p in self.actionParameters:
            if p.get("key") == key:
                return p.get("value")
        return None


@dataclass
class OrderEdge:
    edgeId: str
    sequenceId: int
    released: bool
    startNodeId: str
    endNodeId: str
    actions: List[OrderEdgeAction] = field(default_factory=list)


@dataclass
class Order:
    headerId: int
    timestamp: str
    serialNumber: str
    orderId: str
    orderUpdateId: int
    taskId: int
    taskType: TaskType
    destination: Optional[Destination]
    seq: int
    nodes: List[OrderNode]
    edges: List[OrderEdge]

    @classmethod
    def from_json(cls, data: dict) -> "Order":
        nodes = [
            OrderNode(
                nodeId=n["nodeId"],
                sequenceId=n["sequenceId"],
                released=n["released"],
                nodePosition=OrderNodePosition(
                    x=n["nodePosition"]["x"],
                    y=n["nodePosition"]["y"],
                    theta=n["nodePosition"].get("theta"),
                    mapId=n["nodePosition"]["mapId"],
                ),
            )
            for n in data.get("nodes", [])
        ]
        edges = [
            OrderEdge(
                edgeId=e["edgeId"],
                sequenceId=e["sequenceId"],
                released=e["released"],
                startNodeId=e["startNodeId"],
                endNodeId=e["endNodeId"],
                actions=[
                    OrderEdgeAction(
                        actionId=a["actionId"],
                        actionType=ActionType(a["actionType"]),
                        blockingType=a["blockingType"],
                        actionParameters=a.get("actionParameters", []),
                    )
                    for a in e.get("actions", [])
                ],
            )
            for e in (data.get("edges") or [])
        ]
        return cls(
            headerId=data["headerId"],
            timestamp=data["timestamp"],
            serialNumber=data["serialNumber"],
            orderId=data["orderId"],
            orderUpdateId=data["orderUpdateId"],
            taskId=data["taskId"],
            taskType=TaskType(data["taskType"]),
            destination=Destination(data["destination"])
            if data.get("destination") else None,
            seq=data["seq"],
            nodes=nodes,
            edges=edges,
        )


# ─────────────────────────── 8-3 instantAction (parsing) ───────────────────────────

@dataclass
class InstantAction:
    actionId: str
    actionType: ActionType
    blockingType: str

    @classmethod
    def from_json(cls, data: dict) -> "InstantAction":
        return cls(
            actionId=data["actionId"],
            actionType=ActionType(data["actionType"]),
            blockingType=data["blockingType"],
        )
