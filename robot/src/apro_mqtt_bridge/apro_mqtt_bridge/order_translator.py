"""VDA5050 Order JSON → apro_interfaces/WaypointPath 변환 (S14P31A109-118).

설계 결정 (사용자 Q3~Q5):
- Q3: nodePosition은 페어 중점 좌표 (ADR-0019 페어 중점 path와 일치)
- Q4: lift/lower task는 nodes 1개 + edges null/empty → /lift_cmd Bool 분기, 빈 path
- Q5: setMotionMode reverse가 한 edge에 있으면 그 edge부터 다음 forward 액션까지 reverse 유지

PoC 단순화 (S14P31A109-118 1차):
- 한 order 내에서 reverse/forward가 혼합될 경우 — 첫 reverse 액션이 발견되면
  전체 path.reverse=True로 단순 매핑.
- 정확한 segment-별 reverse 지원은 메시지 구조 확장이 필요 (별도 ADR).
"""
import math
from typing import Tuple

from apro_interfaces.msg import Waypoint, WaypointPath
from geometry_msgs.msg import Quaternion

from apro_mqtt_bridge.vda5050_schemas import (
    ActionType,
    MotionMode,
    Order,
    TaskType,
)


def _yaw_to_quaternion(yaw):
    q = Quaternion()
    if yaw is None:
        q.w = 1.0
        return q
    q.z = math.sin(yaw / 2.0)
    q.w = math.cos(yaw / 2.0)
    return q


def translate_order_to_waypoint_path(order: Order) -> Tuple[WaypointPath, bool]:
    """Order → (WaypointPath, is_move_task).

    Returns:
        path: WaypointPath. taskType이 move면 nodes → waypoints[] 변환.
              lift/lower면 빈 waypoints + order_id만 채움.
        is_move_task: True if move (path 발행 대상),
                      False if lift/lower (호출 측에서 /lift_cmd Bool 분기).
    """
    path = WaypointPath()
    path.order_id = order.orderId

    if order.taskType != TaskType.MOVE:
        # lift / lower: 빈 path. 호출 측에서 /lift_cmd Bool 분기 publish.
        path.waypoints = []
        path.reverse = False
        return path, False

    # ── taskType == move ──
    sorted_nodes = sorted(order.nodes, key=lambda n: n.sequenceId)
    sorted_edges = sorted(order.edges, key=lambda e: e.sequenceId)

    # Q5: edges 순회하며 setMotionMode 액션 추적.
    # PoC 단순화 — 한 번이라도 reverse mode가 보이면 path.reverse=True.
    reverse_seen = False
    for edge in sorted_edges:
        for action in edge.actions:
            if action.actionType == ActionType.SET_MOTION_MODE:
                mode = action.get_param('mode')
                if mode == MotionMode.REVERSE.value:
                    reverse_seen = True
                    break
        if reverse_seen:
            break

    path.reverse = reverse_seen

    # nodes → Waypoint 변환 (페어 중점 좌표, ADR-0019)
    for node in sorted_nodes:
        wp = Waypoint()
        wp.node_id = node.nodeId
        wp.pose.position.x = float(node.nodePosition.x)
        wp.pose.position.y = float(node.nodePosition.y)
        wp.pose.position.z = 0.0
        wp.pose.orientation = _yaw_to_quaternion(node.nodePosition.theta)
        wp.action = Waypoint.ACTION_MOVE
        path.waypoints.append(wp)

    return path, True
