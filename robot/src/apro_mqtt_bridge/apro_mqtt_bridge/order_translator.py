"""VDA5050 Order JSON → apro_interfaces/WaypointPath 변환 (S14P31A109-118).

설계 결정 (사용자 Q3~Q5):
- Q3: nodePosition은 페어 중점 좌표 (ADR-0019 페어 중점 path와 일치)
- Q4: lift/lower task는 nodes 1개 + edges null/empty → /lift_cmd Bool 분기, 빈 path
- Q5: setMotionMode reverse가 한 edge에 있으면 그 edge부터 다음 forward 액션까지 reverse 유지

S14P31A109-304 정정 (PoC 단순화 제거):
  이전 PoC: "한 번이라도 reverse mode가 보이면 path.reverse=True" — segment 방향이
  바뀌는 90° 코너에서 페어 yaw 정렬이 안 되어 follower_node 의 pure pursuit 이
  자전거 호로 발산 → 무한 후진 (시뮬 검증).

  현 구현:
  - 첫 edge 의 setMotionMode 로 path.reverse 결정 (없으면 default REVERSE).
  - 각 segment 의 페어 yaw 계산 (reverse 면 segment 방향 + π).
  - waypoints 맨 앞에 시작 ROTATE 삽입 (first segment pair_yaw 기준) —
    페어 spawn yaw 와 일치하면 _handle_rotate 가 즉시 done (noop).
    일치 안 하면 자전 회전 후 first segment 진입 → 4륜차 곡선 보정 방지.
  - 인접 segment 의 페어 yaw 가 다르면 그 사이 노드에 ACTION_ROTATE waypoint
    자동 삽입 → follower_node._handle_rotate 가 페어 회전 처리.

  한계 (별도 ADR 로 후속):
  - mid-path mode 변경 (edge[0] reverse → edge[k] forward) 은 첫 mode 기준 통일.
    ACTION_ROTATE 가 페어 yaw 를 다음 segment 진행 방향에 맞춰 회전시키므로
    vx 부호 + yaw 의 조합으로 backend 의도와 동일한 좌표 진행은 보장.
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

# 코너 ROTATE 삽입 임계 — 이보다 작은 yaw 차이는 회전 불필요로 판단.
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


def _extract_first_mode(sorted_edges: List[OrderEdge]) -> str:
    """첫 edge 의 setMotionMode 를 반환 (없으면 _DEFAULT_START_MODE)."""
    if not sorted_edges:
        return _DEFAULT_START_MODE
    for action in sorted_edges[0].actions:
        if action.actionType == ActionType.SET_MOTION_MODE:
            mode = action.get_param('mode')
            if mode in (MotionMode.FORWARD.value, MotionMode.REVERSE.value):
                return mode
    return _DEFAULT_START_MODE


def _segment_pair_yaws(sorted_nodes: List[OrderNode],
                      reverse: bool) -> List[float]:
    """각 segment 의 페어 yaw (정면 방향).

    reverse=True 면 페어가 -yaw 방향으로 후진해 segment 도달
        → pair_yaw = segment 방향 + π.
    reverse=False 면 페어 정면 = segment 방향.
    """
    yaws = []
    for i in range(len(sorted_nodes) - 1):
        a = sorted_nodes[i].nodePosition
        b = sorted_nodes[i + 1].nodePosition
        seg_dir = math.atan2(b.y - a.y, b.x - a.x)
        pair_yaw = seg_dir + math.pi if reverse else seg_dir
        yaws.append(_normalize_angle(pair_yaw))
    return yaws


def split_path_by_rotate(path: WaypointPath) -> List[WaypointPath]:
    """단일 WaypointPath 를 ROTATE 경계 기준으로 sub-path 들로 분할.

    동기 (S14P31A109-304):
      pure_pursuit.find_lookahead_point_on_path 가 path 전체를 보고 lookahead 를
      보간하므로, 한 path 안에 ROTATE + 다음 segment 가 함께 있으면 lookahead 가
      코너 너머 segment 로 미리 보간되어 페어가 곡선 보정 → 발산 (시뮬 검증).

      rviz_demo 의 path_publisher 패턴: 각 회전 후 단일 segment 가 한 path.
      이 분할은 그 패턴을 자동 적용.

    분할 규칙:
      각 ROTATE waypoint (단, 첫 wp 가 ROTATE 인 경우 제외) 가 새 sub-path 의
      시작. 결과: [..MOVE..] | [ROTATE..MOVE..] | [ROTATE..MOVE..] | ...

    Returns:
      List[WaypointPath]. 각 sub-path 는 같은 reverse 플래그 유지.
      order_id 는 '{order_id}#part{i}' 형식 (단일 sub-path 면 원본 order_id).
    """
    if not path.waypoints:
        return [path]

    groups = []
    current = []
    for wp in path.waypoints:
        if wp.action == Waypoint.ACTION_ROTATE and current:
            groups.append(current)
            current = [wp]
        else:
            current.append(wp)
    if current:
        groups.append(current)

    if len(groups) == 1:
        return [path]

    # 같은 order 의 모든 sub-path 가 원본 order_id 그대로 발행.
    # mqtt_client_node 의 STATE_ARRIVED matching (msg.order_id == in_flight.orderId)
    # 호환. sub-path 추적은 mqtt_client_node 의 _pending_sub_paths 가 담당.
    sub_paths = []
    for group in groups:
        sub = WaypointPath()
        sub.header = path.header
        sub.order_id = path.order_id
        sub.waypoints = group
        sub.reverse = path.reverse
        sub_paths.append(sub)
    return sub_paths


def translate_order_to_waypoint_path(order: Order) -> Tuple[WaypointPath, bool]:
    """Order → (WaypointPath, is_move_task).

    Returns:
        path: WaypointPath. move task 면 nodes → waypoints[] +
              segment 방향이 바뀌는 코너에 ACTION_ROTATE 자동 삽입.
              lift/lower 면 빈 waypoints + order_id 만.
        is_move_task: True if move (path 발행 대상),
                      False if lift/lower (/lift_cmd Bool 분기).
    """
    path = WaypointPath()
    path.order_id = order.orderId

    if order.taskType != TaskType.MOVE:
        path.waypoints = []
        path.reverse = False
        return path, False

    sorted_nodes = sorted(order.nodes, key=lambda n: n.sequenceId)
    sorted_edges = sorted(order.edges, key=lambda e: e.sequenceId)

    first_mode = _extract_first_mode(sorted_edges)
    path.reverse = (first_mode == MotionMode.REVERSE.value)

    pair_yaws = _segment_pair_yaws(sorted_nodes, path.reverse)

    # 시작 ROTATE: 페어 spawn yaw 와 first segment 의 페어 yaw 가 다른 경우 대응.
    # 일치하면 follower_node._handle_rotate 가 yaw_tolerance(~2°) 안으로 판정해
    # 즉시 done → noop. 일치 안 하면 자전 회전 후 first segment 진입.
    # 이 ROTATE 없으면 pure pursuit 이 시작부터 곡선 보정으로 yaw 정렬하면서
    # path 추종 → "후진-ROTATE-전진" 분리가 외부에서 안 보이는 4륜차 곡선 동작.
    if pair_yaws and sorted_nodes:
        start_rotate = Waypoint()
        start_rotate.node_id = sorted_nodes[0].nodeId + '_start_rotate'
        start_rotate.pose.position.x = float(sorted_nodes[0].nodePosition.x)
        start_rotate.pose.position.y = float(sorted_nodes[0].nodePosition.y)
        start_rotate.pose.position.z = 0.0
        start_rotate.pose.orientation = _yaw_to_quaternion(pair_yaws[0])
        start_rotate.action = Waypoint.ACTION_ROTATE
        path.waypoints.append(start_rotate)

    for i, node in enumerate(sorted_nodes):
        # MOVE waypoint (페어 중점 좌표, ADR-0019)
        move_wp = Waypoint()
        move_wp.node_id = node.nodeId
        move_wp.pose.position.x = float(node.nodePosition.x)
        move_wp.pose.position.y = float(node.nodePosition.y)
        move_wp.pose.position.z = 0.0
        move_wp.pose.orientation = _yaw_to_quaternion(node.nodePosition.theta)
        move_wp.action = Waypoint.ACTION_MOVE
        path.waypoints.append(move_wp)

        # 코너 ROTATE: 중간 노드 (0 < i < last) 에서, 인접 segment 페어 yaw 가
        # 다르면 다음 segment 진입 전 회전 waypoint 자동 삽입.
        if 0 < i < len(sorted_nodes) - 1:
            prev_yaw = pair_yaws[i - 1]
            next_yaw = pair_yaws[i]
            yaw_diff = _normalize_angle(next_yaw - prev_yaw)
            if abs(yaw_diff) > _YAW_INSERT_EPS:
                rotate_wp = Waypoint()
                rotate_wp.node_id = node.nodeId + '_rotate'
                rotate_wp.pose.position.x = float(node.nodePosition.x)
                rotate_wp.pose.position.y = float(node.nodePosition.y)
                rotate_wp.pose.position.z = 0.0
                rotate_wp.pose.orientation = _yaw_to_quaternion(next_yaw)
                rotate_wp.action = Waypoint.ACTION_ROTATE
                path.waypoints.append(rotate_wp)

    return path, True
