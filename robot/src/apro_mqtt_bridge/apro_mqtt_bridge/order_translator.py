"""VDA5050 Order JSON → apro_interfaces/WaypointPath sub-paths 변환.

설계 (S14P31A109-118 + 304 갱신):
  - Order → 페어 중점 좌표(ADR-0019) 기반 WaypointPath sub-path 들.
  - 각 sub-path 는 단일 mode (forward/reverse) + 단일 진행 방향 segment 시퀀스.
  - sub-path 사이 경계는 모드 변경 또는 진행 방향 변경 (페어 yaw 차이 > EPS) 코너.
  - 경계에 ACTION_ROTATE 자동 삽입 → follower_node 가 자전/페어 회전.

S14P31A109-304 B-3 갱신 (mid-path mode-aware):
  이전 버전: 한 task 안 모든 segment 를 첫 edge mode 로 통일. mid-path mode 변경
  (setMotionMode 가 중간 edge 에 있는 경우) 손실 → 페어 yaw 가 BE invariant 와
  최대 180° 어긋남 → 다음 task 시작 시 자전 180° 회전.

  현 구현:
  - BE 정책 "setMotionMode 없는 edge 는 이전 edge mode 유지" 반영.
    첫 edge mode 없으면 _DEFAULT_START_MODE (= REVERSE).
  - segment 별 mode 따라 pair_yaw = segment_dir if forward else segment_dir + π.
  - 인접 segment 의 (mode 다르거나) (pair_yaw 차이 > EPS) 면 sub-path 분할 +
    그 코너에 ROTATE waypoint 삽입 (target = 다음 segment pair_yaw).
  - 각 sub-path 의 reverse 플래그는 그 sub-path 의 mode 로 정확히 설정.

호출 흐름:
  Order → translate_order_to_sub_paths(order) → List[WaypointPath] +
  is_move_task. mqtt_client_node 가 첫 sub-path publish, 나머지는 pending →
  STATE_ARRIVED 마다 pop+publish.
"""
import math
from typing import List, Tuple

from apro_interfaces.msg import Waypoint, WaypointPath
from geometry_msgs.msg import Quaternion

from apro_mqtt_bridge.vda5050_schemas import (
    ActionType,
    MotionMode,
    Order,
    OrderEdge,
    OrderNode,
    TaskType,
)


# 첫 edge 에 setMotionMode 가 없을 때 기본 모드
# (backend path_service.determine_start_motion_mode 의 fallback 과 일치).
_DEFAULT_START_MODE = MotionMode.REVERSE.value

# sub-path 분할 임계 — 인접 segment 의 페어 yaw 차이가 이보다 작고 mode 도
# 같으면 직선 연속 → 같은 sub-path. 이보다 크거나 mode 다르면 분할.
_YAW_INSERT_EPS = math.radians(2.0)


def _yaw_to_quaternion(yaw):
    q = Quaternion()
    if yaw is None:
        q.w = 1.0
        return q
    q.z = math.sin(yaw / 2.0)
    q.w = math.cos(yaw / 2.0)
    return q


def _normalize_angle(yaw: float) -> float:
    """yaw 를 [-π, π] 로 정규화."""
    return math.atan2(math.sin(yaw), math.cos(yaw))


def _extract_edge_modes(sorted_edges: List[OrderEdge]) -> List[str]:
    """각 edge 의 mode 추출. setMotionMode 없는 edge 는 이전 mode 유지.

    BE path_service 정책 일치:
      - 첫 edge 에 mode 없으면 _DEFAULT_START_MODE.
      - 이후 edge 에 mode 없으면 이전 edge mode 유지.
    """
    modes: List[str] = []
    prev = _DEFAULT_START_MODE
    for edge in sorted_edges:
        mode = None
        for action in edge.actions:
            if action.actionType == ActionType.SET_MOTION_MODE:
                m = action.get_param('mode')
                if m in (MotionMode.FORWARD.value, MotionMode.REVERSE.value):
                    mode = m
                    break
        if mode is None:
            mode = prev
        modes.append(mode)
        prev = mode
    return modes


def _segment_pair_yaws(sorted_nodes: List[OrderNode],
                      modes: List[str]) -> List[float]:
    """각 segment 의 페어 yaw (정면 방향).

    mode=forward 면 페어 정면 = segment 진행 방향 (yaw = segment_dir).
    mode=reverse 면 페어 정면 = segment 진행 반대 (yaw = segment_dir + π).
    """
    yaws = []
    for i in range(len(sorted_nodes) - 1):
        a = sorted_nodes[i].nodePosition
        b = sorted_nodes[i + 1].nodePosition
        seg_dir = math.atan2(b.y - a.y, b.x - a.x)
        is_reverse = (modes[i] == MotionMode.REVERSE.value)
        pair_yaw = seg_dir + math.pi if is_reverse else seg_dir
        yaws.append(_normalize_angle(pair_yaw))
    return yaws


def _move_waypoint(node: OrderNode) -> Waypoint:
    wp = Waypoint()
    wp.node_id = node.nodeId
    wp.pose.position.x = float(node.nodePosition.x)
    wp.pose.position.y = float(node.nodePosition.y)
    wp.pose.position.z = 0.0
    wp.pose.orientation = _yaw_to_quaternion(node.nodePosition.theta)
    wp.action = Waypoint.ACTION_MOVE
    return wp


def _rotate_waypoint(at_node: OrderNode, target_yaw: float,
                     suffix: str) -> Waypoint:
    wp = Waypoint()
    wp.node_id = at_node.nodeId + suffix
    wp.pose.position.x = float(at_node.nodePosition.x)
    wp.pose.position.y = float(at_node.nodePosition.y)
    wp.pose.position.z = 0.0
    wp.pose.orientation = _yaw_to_quaternion(target_yaw)
    wp.action = Waypoint.ACTION_ROTATE
    return wp


def _empty_path(order_id: str) -> WaypointPath:
    p = WaypointPath()
    p.order_id = order_id
    p.waypoints = []
    p.reverse = False
    return p


def translate_order_to_sub_paths(order: Order) -> Tuple[List[WaypointPath], bool]:
    """Order → (sub_paths, is_move_task).

    Returns:
        sub_paths: List[WaypointPath]. move task 면 segment 별 mode 와 진행 방향에
                   맞춰 분할된 sub-path 들. 각 sub-path 의 첫 wp 는 ROTATE
                   (시작 정렬 또는 코너 회전), 이후 MOVE 들.
                   lift/lower 면 [빈 path 1개] (order_id 만 채움).
        is_move_task: True if move, False if lift/lower.
    """
    if order.taskType != TaskType.MOVE:
        return [_empty_path(order.orderId)], False

    sorted_nodes = sorted(order.nodes, key=lambda n: n.sequenceId)
    sorted_edges = sorted(order.edges, key=lambda e: e.sequenceId)

    # nodes 1 개 이하 또는 edges 없으면 빈 path (방어).
    if len(sorted_nodes) < 2 or not sorted_edges:
        return [_empty_path(order.orderId)], True

    modes = _extract_edge_modes(sorted_edges)
    pair_yaws = _segment_pair_yaws(sorted_nodes, modes)

    sub_paths: List[WaypointPath] = []

    # 첫 sub-path: 시작 ROTATE + MOVE 0
    current = WaypointPath()
    current.order_id = order.orderId
    current.reverse = (modes[0] == MotionMode.REVERSE.value)
    current.waypoints.append(
        _rotate_waypoint(sorted_nodes[0], pair_yaws[0], '_start_rotate')
    )
    current.waypoints.append(_move_waypoint(sorted_nodes[0]))

    # segment 별로 MOVE 추가. 경계 (mode 변경 또는 yaw 변경) 면 sub-path 분할.
    for i in range(len(sorted_nodes) - 1):
        # segment i: sorted_nodes[i] → sorted_nodes[i+1], mode = modes[i],
        # pair_yaw = pair_yaws[i]. 현재 segment 의 끝 노드 MOVE 를 추가하기 전에
        # 이전 segment 와의 경계를 검사.
        if i > 0:
            mode_changed = (modes[i] != modes[i - 1])
            yaw_diff = abs(_normalize_angle(pair_yaws[i] - pair_yaws[i - 1]))
            if mode_changed or yaw_diff > _YAW_INSERT_EPS:
                # 현재 sub-path 종료 + 새 sub-path 시작.
                # 이전 segment 의 끝 노드 (sorted_nodes[i]) MOVE 는 이전
                # sub-path 의 마지막. 새 sub-path 는 같은 위치에서 ROTATE.
                sub_paths.append(current)
                current = WaypointPath()
                current.order_id = order.orderId
                current.reverse = (modes[i] == MotionMode.REVERSE.value)
                current.waypoints.append(
                    _rotate_waypoint(sorted_nodes[i], pair_yaws[i], '_rotate')
                )
        # segment i 의 끝 노드 MOVE 추가
        current.waypoints.append(_move_waypoint(sorted_nodes[i + 1]))

    sub_paths.append(current)
    return sub_paths, True
