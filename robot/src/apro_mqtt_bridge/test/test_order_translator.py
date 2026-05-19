"""order_translator 단위 테스트 (S14P31A109-304).

시작 ROTATE + 코너 ROTATE 자동 삽입 + first_mode 기준 통일 검증.

waypoint 시퀀스 일반 형태 (move task):
  [ROTATE@first(start_rotate), MOVE 0, MOVE 1, (ROTATE@corner), MOVE 2, ...]
"""
import math

import pytest

from apro_mqtt_bridge.order_translator import (
    split_path_by_rotate,
    translate_order_to_waypoint_path,
)
from apro_mqtt_bridge.vda5050_schemas import Order


def _make_order(task_type='move', nodes=None, edges=None, order_id='test-order'):
    return Order.from_json({
        'headerId': 0,
        'timestamp': '2026-05-19T00:00:00.000Z',
        'version': '2.0.0',
        'manufacturer': 'apro',
        'serialNumber': 'robot1',
        'orderId': order_id,
        'orderUpdateId': 0,
        'taskId': 1,
        'taskType': task_type,
        'destination': 'entry' if task_type == 'move' else None,
        'seq': 1,
        'nodes': nodes or [],
        'edges': edges or [],
    })


def _node(node_id, sequenceId, x, y, theta=None):
    return {
        'nodeId': node_id,
        'sequenceId': sequenceId,
        'released': True,
        'nodePosition': {'x': x, 'y': y, 'theta': theta, 'mapId': 'apro_map'},
        'actions': [],
    }


def _edge(edge_id, sequenceId, start, end, mode=None):
    actions = []
    if mode is not None:
        actions.append({
            'actionId': f'a-{edge_id}',
            'actionType': 'setMotionMode',
            'blockingType': 'HARD',
            'actionParameters': [{'key': 'mode', 'value': mode}],
        })
    return {
        'edgeId': edge_id,
        'sequenceId': sequenceId,
        'released': True,
        'startNodeId': start,
        'endNodeId': end,
        'actions': actions,
    }


def _quat_to_yaw(q):
    """단순 yaw 추출 (qx=qy=0 가정)."""
    return 2.0 * math.atan2(q.z, q.w)


# ─── lift/lower task ───

def test_lift_task_returns_empty_path():
    order = _make_order(task_type='lift', nodes=[_node('3', 1, 0.0, 0.875)])
    path, is_move = translate_order_to_waypoint_path(order)
    assert path.order_id == 'test-order'
    assert len(path.waypoints) == 0
    assert path.reverse is False
    assert is_move is False


def test_lower_task_returns_empty_path():
    order = _make_order(task_type='lower', nodes=[_node('3', 1, 0.0, 0.875)])
    _, is_move = translate_order_to_waypoint_path(order)
    assert is_move is False


# ─── 시작 ROTATE 자동 삽입 ───

def test_start_rotate_inserted_at_head():
    """move task: waypoints[0] 은 항상 시작 ROTATE (first segment pair_yaw)."""
    # 6 → 5 reverse: first segment 방향 = π, pair_yaw = π + π = 0
    order = _make_order(
        nodes=[_node('6', 1, 0.0, 0.0), _node('5', 3, -0.875, 0.0)],
        edges=[_edge('6_5', 2, '6', '5', mode='reverse')],
    )
    path, _ = translate_order_to_waypoint_path(order)

    start = path.waypoints[0]
    assert start.action == 1  # ACTION_ROTATE
    assert start.node_id == '6_start_rotate'
    assert start.pose.position.x == pytest.approx(0.0)
    assert start.pose.position.y == pytest.approx(0.0)
    assert _quat_to_yaw(start.pose.orientation) == pytest.approx(0.0, abs=1e-6)


def test_start_rotate_forward_target_matches_segment_dir():
    """forward 모드 시작 ROTATE: target_yaw = first segment 방향 (π 추가 없음)."""
    # a → b +Y forward: pair_yaw = π/2
    order = _make_order(
        nodes=[_node('a', 1, 0.0, 0.0), _node('b', 3, 0.0, 1.0)],
        edges=[_edge('a_b', 2, 'a', 'b', mode='forward')],
    )
    path, _ = translate_order_to_waypoint_path(order)
    assert _quat_to_yaw(path.waypoints[0].pose.orientation) == pytest.approx(
        math.pi / 2, abs=1e-6,
    )


# ─── 직선 (코너 없음) ───

def test_straight_reverse_2_nodes_only_start_rotate():
    """단순 직선 reverse path: 시작 ROTATE + 2 MOVE only, no corner ROTATE."""
    order = _make_order(
        nodes=[_node('6', 1, 0.0, 0.0), _node('5', 3, -0.875, 0.0)],
        edges=[_edge('6_5', 2, '6', '5', mode='reverse')],
    )
    path, is_move = translate_order_to_waypoint_path(order)
    assert is_move is True
    assert path.reverse is True
    assert len(path.waypoints) == 3
    assert [w.action for w in path.waypoints] == [1, 0, 0]
    assert [w.node_id for w in path.waypoints] == ['6_start_rotate', '6', '5']


def test_straight_forward_2_nodes_only_start_rotate():
    order = _make_order(
        nodes=[_node('3', 1, 0.0, 0.0), _node('4', 3, 0.875, 0.0)],
        edges=[_edge('3_4', 2, '3', '4', mode='forward')],
    )
    path, _ = translate_order_to_waypoint_path(order)
    assert path.reverse is False
    assert len(path.waypoints) == 3
    assert [w.action for w in path.waypoints] == [1, 0, 0]


def test_collinear_3_nodes_no_corner_rotate():
    """일직선 3 nodes: 시작 ROTATE 만, 코너 ROTATE 없음."""
    order = _make_order(
        nodes=[
            _node('a', 1, 0.0, 0.0),
            _node('b', 3, 1.0, 0.0),
            _node('c', 5, 2.0, 0.0),
        ],
        edges=[
            _edge('a_b', 2, 'a', 'b', mode='forward'),
            _edge('b_c', 4, 'b', 'c'),
        ],
    )
    path, _ = translate_order_to_waypoint_path(order)
    assert len(path.waypoints) == 4
    assert [w.action for w in path.waypoints] == [1, 0, 0, 0]


# ─── 코너 ROTATE 자동 삽입 ───

def test_corner_reverse_inserts_rotate():
    """90° 코너 reverse path: 시작 ROTATE + 중간 코너 ROTATE.

    6 (0,0) → 5 (-0.875, 0) reverse → 2 (-0.875, 0.875) reverse 유지.
    페어 yaw: segment 6→5 = 0 (reverse → π+π). segment 5→2 = -π/2.
    예상: [ROTATE@6_start(0), MOVE 6, MOVE 5, ROTATE@5(-π/2), MOVE 2]
    """
    order = _make_order(
        nodes=[
            _node('6', 1, 0.0, 0.0),
            _node('5', 3, -0.875, 0.0),
            _node('2', 5, -0.875, 0.875),
        ],
        edges=[
            _edge('6_5', 2, '6', '5', mode='reverse'),
            _edge('5_2', 4, '5', '2'),
        ],
    )
    path, _ = translate_order_to_waypoint_path(order)
    assert path.reverse is True
    assert len(path.waypoints) == 5
    assert [w.action for w in path.waypoints] == [1, 0, 0, 1, 0]
    assert [w.node_id for w in path.waypoints] == [
        '6_start_rotate', '6', '5', '5_rotate', '2',
    ]

    # 시작 ROTATE: first segment pair_yaw = 0
    assert _quat_to_yaw(path.waypoints[0].pose.orientation) == pytest.approx(
        0.0, abs=1e-6,
    )
    # 코너 ROTATE: target = -π/2
    corner = path.waypoints[3]
    assert _quat_to_yaw(corner.pose.orientation) == pytest.approx(
        -math.pi / 2, abs=1e-6,
    )
    assert corner.pose.position.x == pytest.approx(-0.875)
    assert corner.pose.position.y == pytest.approx(0.0)


def test_corner_forward_target_yaw():
    """forward 모드 코너: target_yaw = segment 진행 방향."""
    order = _make_order(
        nodes=[
            _node('a', 1, 0.0, 0.0),
            _node('b', 3, 1.0, 0.0),
            _node('c', 5, 1.0, 1.0),
        ],
        edges=[
            _edge('a_b', 2, 'a', 'b', mode='forward'),
            _edge('b_c', 4, 'b', 'c'),
        ],
    )
    path, _ = translate_order_to_waypoint_path(order)
    assert path.reverse is False
    assert len(path.waypoints) == 5
    assert path.waypoints[3].action == 1
    assert _quat_to_yaw(path.waypoints[3].pose.orientation) == pytest.approx(
        math.pi / 2, abs=1e-6,
    )


# ─── mixed mode (사용자 보고한 무한 후진 케이스) ───

def test_mixed_mode_path_uses_first_mode_with_corner_rotates():
    """4 nodes mixed mode → 시작 ROTATE + 2 코너 ROTATE.

    6 (0,0) -[reverse]→ 5 (-0.875,0) -[]→ 2 (-0.875,0.875) -[forward]→ 3 (0,0.875).
    예상 waypoints (7):
      ROTATE@6_start(0) → MOVE 6 → MOVE 5 → ROTATE@5(-π/2) → MOVE 2
                       → ROTATE@2(π) → MOVE 3
    """
    order = _make_order(
        nodes=[
            _node('6', 1, 0.0, 0.0),
            _node('5', 3, -0.875, 0.0),
            _node('2', 5, -0.875, 0.875),
            _node('3', 7, 0.0, 0.875),
        ],
        edges=[
            _edge('6_5', 2, '6', '5', mode='reverse'),
            _edge('5_2', 4, '5', '2'),
            _edge('2_3', 6, '2', '3', mode='forward'),
        ],
    )
    path, _ = translate_order_to_waypoint_path(order)
    assert path.reverse is True
    assert len(path.waypoints) == 7
    assert [w.action for w in path.waypoints] == [1, 0, 0, 1, 0, 1, 0]
    assert [w.node_id for w in path.waypoints] == [
        '6_start_rotate', '6', '5', '5_rotate', '2', '2_rotate', '3',
    ]

    # 시작 ROTATE @ 6: first segment 6→5 (-X) reverse → 0
    assert _quat_to_yaw(path.waypoints[0].pose.orientation) == pytest.approx(
        0.0, abs=1e-6,
    )
    # 코너 ROTATE @ 5: segment 5→2 (+Y) reverse → -π/2
    assert _quat_to_yaw(path.waypoints[3].pose.orientation) == pytest.approx(
        -math.pi / 2, abs=1e-6,
    )
    # 코너 ROTATE @ 2: segment 2→3 (+X) reverse → π
    assert _quat_to_yaw(path.waypoints[5].pose.orientation) == pytest.approx(
        math.pi, abs=1e-6,
    )


# ─── 시뮬 spawn yaw=-π/2 호환 케이스 ───

def test_sim_first_segment_plus_y_reverse_matches_spawn_yaw():
    """시뮬 spawn yaw=-π/2 와 호환되려면 first segment 가 +Y reverse 여야.

    그 경우 시작 ROTATE target = π/2 + π = -π/2 → spawn 과 일치 → noop.
    """
    order = _make_order(
        nodes=[_node('a', 1, 0.0, 0.0), _node('b', 3, 0.0, 0.875)],
        edges=[_edge('a_b', 2, 'a', 'b', mode='reverse')],
    )
    path, _ = translate_order_to_waypoint_path(order)
    assert _quat_to_yaw(path.waypoints[0].pose.orientation) == pytest.approx(
        -math.pi / 2, abs=1e-6,
    )


# ─── default mode ───

def test_default_mode_when_no_setMotionMode():
    """첫 edge 에 setMotionMode 없으면 default REVERSE."""
    order = _make_order(
        nodes=[_node('a', 1, 0.0, 0.0), _node('b', 3, 1.0, 0.0)],
        edges=[_edge('a_b', 2, 'a', 'b')],
    )
    path, _ = translate_order_to_waypoint_path(order)
    assert path.reverse is True


# ─── split_path_by_rotate (Task 304 옵션 A) ───

def test_split_single_segment_no_split():
    """단일 segment path: ROTATE 1개 (시작) + MOVE → 분할 안 됨, 1 sub-path."""
    order = _make_order(
        nodes=[_node('a', 1, 0.0, 0.0), _node('b', 3, 1.0, 0.0)],
        edges=[_edge('a_b', 2, 'a', 'b', mode='forward')],
    )
    path, _ = translate_order_to_waypoint_path(order)
    # [ROTATE@start, MOVE a, MOVE b] — ROTATE 1 개라 분할 안 됨
    subs = split_path_by_rotate(path)
    assert len(subs) == 1
    assert subs[0].order_id == 'test-order'
    assert len(subs[0].waypoints) == 3


def test_split_corner_path_into_two():
    """90° 코너 path: 시작 ROTATE + 코너 ROTATE → 2 sub-path."""
    order = _make_order(
        nodes=[
            _node('a', 1, 0.0, 0.0),
            _node('b', 3, 1.0, 0.0),
            _node('c', 5, 1.0, 1.0),
        ],
        edges=[
            _edge('a_b', 2, 'a', 'b', mode='forward'),
            _edge('b_c', 4, 'b', 'c'),
        ],
    )
    path, _ = translate_order_to_waypoint_path(order)
    # 입력: [ROTATE@start, MOVE a, MOVE b, ROTATE@b_rotate, MOVE c]
    # 분할: [[ROTATE@start, MOVE a, MOVE b], [ROTATE@b_rotate, MOVE c]]
    subs = split_path_by_rotate(path)
    assert len(subs) == 2
    assert [w.action for w in subs[0].waypoints] == [1, 0, 0]
    assert [w.action for w in subs[1].waypoints] == [1, 0]
    # 모든 sub-path 같은 order_id (STATE_ARRIVED matching 호환)
    assert all(s.order_id == 'test-order' for s in subs)
    # reverse 플래그 유지
    assert all(s.reverse == path.reverse for s in subs)


def test_split_mixed_mode_user_case_into_three():
    """사용자 보고 무한 후진 case (4 nodes mixed mode):
    [ROTATE@start, MOVE 6, MOVE 5, ROTATE@5, MOVE 2, ROTATE@2, MOVE 3]
    → 3 sub-paths.
    """
    order = _make_order(
        nodes=[
            _node('6', 1, 0.0, 0.0),
            _node('5', 3, -0.875, 0.0),
            _node('2', 5, -0.875, 0.875),
            _node('3', 7, 0.0, 0.875),
        ],
        edges=[
            _edge('6_5', 2, '6', '5', mode='reverse'),
            _edge('5_2', 4, '5', '2'),
            _edge('2_3', 6, '2', '3', mode='forward'),
        ],
    )
    path, _ = translate_order_to_waypoint_path(order)
    subs = split_path_by_rotate(path)
    assert len(subs) == 3
    # sub-path 1: [ROTATE@start, MOVE 6, MOVE 5]
    assert [w.action for w in subs[0].waypoints] == [1, 0, 0]
    assert [w.node_id for w in subs[0].waypoints] == [
        '6_start_rotate', '6', '5',
    ]
    # sub-path 2: [ROTATE@5_rotate, MOVE 2]
    assert [w.action for w in subs[1].waypoints] == [1, 0]
    assert [w.node_id for w in subs[1].waypoints] == ['5_rotate', '2']
    # sub-path 3: [ROTATE@2_rotate, MOVE 3]
    assert [w.action for w in subs[2].waypoints] == [1, 0]
    assert [w.node_id for w in subs[2].waypoints] == ['2_rotate', '3']
    # 모든 sub-path 같은 order_id
    assert all(s.order_id == 'test-order' for s in subs)


def test_split_empty_path_returns_single():
    """empty path: 분할 없음, 단일 path 반환."""
    from apro_interfaces.msg import WaypointPath
    empty = WaypointPath()
    empty.order_id = 'lift-task'
    subs = split_path_by_rotate(empty)
    assert len(subs) == 1
    assert subs[0] is empty
