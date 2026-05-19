"""order_translator 단위 테스트 (S14P31A109-304).

코너 ROTATE 자동 삽입 + first_mode 기준 통일 검증.
"""
import math

import pytest

from apro_mqtt_bridge.order_translator import translate_order_to_waypoint_path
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


# ─── 직선 (코너 없음) ───

def test_straight_reverse_2_nodes_no_rotate():
    """단순 직선 reverse path: 2 MOVE only, no ROTATE 삽입."""
    order = _make_order(
        nodes=[_node('6', 1, 0.0, 0.0), _node('5', 3, -0.875, 0.0)],
        edges=[_edge('6_5', 2, '6', '5', mode='reverse')],
    )
    path, is_move = translate_order_to_waypoint_path(order)
    assert is_move is True
    assert path.reverse is True
    assert len(path.waypoints) == 2
    assert [w.action for w in path.waypoints] == [0, 0]
    assert [w.node_id for w in path.waypoints] == ['6', '5']


def test_straight_forward_2_nodes_no_rotate():
    order = _make_order(
        nodes=[_node('3', 1, 0.0, 0.0), _node('4', 3, 0.875, 0.0)],
        edges=[_edge('3_4', 2, '3', '4', mode='forward')],
    )
    path, _ = translate_order_to_waypoint_path(order)
    assert path.reverse is False
    assert len(path.waypoints) == 2


def test_collinear_3_nodes_no_corner_rotate():
    """일직선 3 nodes: 코너 ROTATE 삽입 없음."""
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
    assert len(path.waypoints) == 3
    assert all(w.action == 0 for w in path.waypoints)


# ─── 코너 ROTATE 자동 삽입 ───

def test_corner_reverse_inserts_rotate():
    """90° 코너 reverse path: 중간 노드에 ROTATE 자동 삽입.

    6 (0,0) → 5 (-0.875, 0) reverse → 2 (-0.875, 0.875) reverse 유지.
    페어 yaw: segment 6→5 = π (reverse → π+π=0). segment 5→2 = π/2 (reverse → -π/2).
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
    assert len(path.waypoints) == 4
    assert [w.action for w in path.waypoints] == [0, 0, 1, 0]
    assert [w.node_id for w in path.waypoints] == ['6', '5', '5_rotate', '2']

    rotate_wp = path.waypoints[2]
    assert _quat_to_yaw(rotate_wp.pose.orientation) == pytest.approx(
        -math.pi / 2, abs=1e-6,
    )
    assert rotate_wp.pose.position.x == pytest.approx(-0.875)
    assert rotate_wp.pose.position.y == pytest.approx(0.0)


def test_corner_forward_target_yaw():
    """forward 모드 코너: target_yaw = segment 진행 방향 (π 추가 없음)."""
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
    assert len(path.waypoints) == 4
    assert path.waypoints[2].action == 1
    assert _quat_to_yaw(path.waypoints[2].pose.orientation) == pytest.approx(
        math.pi / 2, abs=1e-6,
    )


# ─── mixed mode (사용자 보고한 무한 후진 케이스) ───

def test_mixed_mode_path_uses_first_mode_with_corner_rotates():
    """사용자 시뮬 무한 후진 케이스: 4 nodes mixed mode.

    6 (0,0) -[reverse]→ 5 (-0.875,0) -[]→ 2 (-0.875,0.875) -[forward]→ 3 (0,0.875).
    PoC 한계: mid-path forward 무시 + first_mode=reverse 기준 통일.
    각 segment 의 페어 yaw 가 회전으로 정렬되므로 backend 의도와 같은 좌표 진행.

    예상 waypoints (6):
      MOVE 6 → MOVE 5 → ROTATE @ 5 (target -π/2) → MOVE 2
                     → ROTATE @ 2 (target π) → MOVE 3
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
    assert len(path.waypoints) == 6
    assert [w.action for w in path.waypoints] == [0, 0, 1, 0, 1, 0]
    assert [w.node_id for w in path.waypoints] == [
        '6', '5', '5_rotate', '2', '2_rotate', '3',
    ]

    # ROTATE @ 5 → 다음 segment(5→2, +Y) reverse → -π/2
    yaw_5 = _quat_to_yaw(path.waypoints[2].pose.orientation)
    assert yaw_5 == pytest.approx(-math.pi / 2, abs=1e-6)

    # ROTATE @ 2 → 다음 segment(2→3, +X) reverse → 0 + π = π
    yaw_2 = _quat_to_yaw(path.waypoints[4].pose.orientation)
    assert yaw_2 == pytest.approx(math.pi, abs=1e-6)


# ─── default mode ───

def test_default_mode_when_no_setMotionMode():
    """첫 edge 에 setMotionMode 없으면 default REVERSE 사용."""
    order = _make_order(
        nodes=[_node('a', 1, 0.0, 0.0), _node('b', 3, 1.0, 0.0)],
        edges=[_edge('a_b', 2, 'a', 'b')],
    )
    path, _ = translate_order_to_waypoint_path(order)
    assert path.reverse is True
