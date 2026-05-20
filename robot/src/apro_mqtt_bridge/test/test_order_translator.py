"""order_translator 단위 테스트 (S14P31A109-304 B-3 mode-aware).

translate_order_to_sub_paths 가 segment 별 mode 와 진행 방향에 따라 sub-path 들로
분할하고, 각 sub-path 의 reverse 플래그를 그 sub-path 의 mode 로 설정한다.

waypoint 시퀀스 일반 형태:
  sub-path 0: [ROTATE@first(_start_rotate), MOVE 0, MOVE 1, ...]
  sub-path 1: [ROTATE@corner(_rotate),       MOVE k, ...]
  ...
"""
import math

import pytest

from apro_mqtt_bridge.order_translator import translate_order_to_sub_paths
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

def test_lift_task_returns_empty_sub_path():
    order = _make_order(task_type='lift', nodes=[_node('3', 1, 0.0, 0.875)])
    subs, is_move = translate_order_to_sub_paths(order)
    assert is_move is False
    assert len(subs) == 1
    assert subs[0].order_id == 'test-order'
    assert len(subs[0].waypoints) == 0
    assert subs[0].reverse is False


def test_lower_task_is_not_move():
    order = _make_order(task_type='lower', nodes=[_node('3', 1, 0.0, 0.875)])
    _, is_move = translate_order_to_sub_paths(order)
    assert is_move is False


# ─── 시작 ROTATE 자동 삽입 ───

def test_start_rotate_inserted_at_head():
    """move task: sub-path 0 의 waypoints[0] 은 항상 시작 ROTATE."""
    # 6 → 5 reverse: first segment 방향 = π, pair_yaw = π + π = 0
    order = _make_order(
        nodes=[_node('6', 1, 0.0, 0.0), _node('5', 3, -0.875, 0.0)],
        edges=[_edge('6_5', 2, '6', '5', mode='reverse')],
    )
    subs, _ = translate_order_to_sub_paths(order)
    start = subs[0].waypoints[0]
    assert start.action == 1  # ACTION_ROTATE
    assert start.node_id == '6_start_rotate'
    assert start.pose.position.x == pytest.approx(0.0)
    assert start.pose.position.y == pytest.approx(0.0)
    assert _quat_to_yaw(start.pose.orientation) == pytest.approx(0.0, abs=1e-6)


def test_start_rotate_forward_target_matches_segment_dir():
    """forward 모드 시작 ROTATE: target_yaw = first segment 방향 (π 추가 없음)."""
    order = _make_order(
        nodes=[_node('a', 1, 0.0, 0.0), _node('b', 3, 0.0, 1.0)],
        edges=[_edge('a_b', 2, 'a', 'b', mode='forward')],
    )
    subs, _ = translate_order_to_sub_paths(order)
    assert _quat_to_yaw(subs[0].waypoints[0].pose.orientation) == pytest.approx(
        math.pi / 2, abs=1e-6,
    )


# ─── 직선 (코너 없음) — 단일 sub-path ───

def test_straight_reverse_2_nodes_single_sub_path():
    """단순 직선 reverse path: 1 sub-path = [ROTATE@start, MOVE, MOVE]."""
    order = _make_order(
        nodes=[_node('6', 1, 0.0, 0.0), _node('5', 3, -0.875, 0.0)],
        edges=[_edge('6_5', 2, '6', '5', mode='reverse')],
    )
    subs, is_move = translate_order_to_sub_paths(order)
    assert is_move is True
    assert len(subs) == 1
    assert subs[0].reverse is True
    assert [w.action for w in subs[0].waypoints] == [1, 0, 0]
    assert [w.node_id for w in subs[0].waypoints] == ['6_start_rotate', '6', '5']


def test_straight_forward_2_nodes_single_sub_path():
    order = _make_order(
        nodes=[_node('3', 1, 0.0, 0.0), _node('4', 3, 0.875, 0.0)],
        edges=[_edge('3_4', 2, '3', '4', mode='forward')],
    )
    subs, _ = translate_order_to_sub_paths(order)
    assert len(subs) == 1
    assert subs[0].reverse is False
    assert [w.action for w in subs[0].waypoints] == [1, 0, 0]


def test_collinear_3_nodes_single_sub_path_no_corner():
    """일직선 3 nodes 같은 mode: 1 sub-path, 코너 ROTATE 없음."""
    order = _make_order(
        nodes=[
            _node('a', 1, 0.0, 0.0),
            _node('b', 3, 1.0, 0.0),
            _node('c', 5, 2.0, 0.0),
        ],
        edges=[
            _edge('a_b', 2, 'a', 'b', mode='forward'),
            _edge('b_c', 4, 'b', 'c'),  # mode 없음 → 이전 forward 유지
        ],
    )
    subs, _ = translate_order_to_sub_paths(order)
    assert len(subs) == 1
    assert subs[0].reverse is False
    assert [w.action for w in subs[0].waypoints] == [1, 0, 0, 0]


# ─── 코너 (방향 변경) — sub-path 분할 ───

def test_corner_reverse_splits_into_two_sub_paths():
    """90° 코너 reverse (mode 동일): 2 sub-paths, 모두 reverse=True.

    6 (0,0) → 5 (-0.875, 0) reverse → 2 (-0.875, 0.875) reverse 유지.
    페어 yaw: segment 6→5 = 0 (=-X+π). segment 5→2 = -π/2 (=+Y+π).
    """
    order = _make_order(
        nodes=[
            _node('6', 1, 0.0, 0.0),
            _node('5', 3, -0.875, 0.0),
            _node('2', 5, -0.875, 0.875),
        ],
        edges=[
            _edge('6_5', 2, '6', '5', mode='reverse'),
            _edge('5_2', 4, '5', '2'),  # mode 없음 → 이전 reverse 유지
        ],
    )
    subs, _ = translate_order_to_sub_paths(order)
    assert len(subs) == 2
    # sub-path 0: [ROTATE@6_start(yaw=0), MOVE 6, MOVE 5]
    assert subs[0].reverse is True
    assert [w.action for w in subs[0].waypoints] == [1, 0, 0]
    assert [w.node_id for w in subs[0].waypoints] == [
        '6_start_rotate', '6', '5',
    ]
    assert _quat_to_yaw(subs[0].waypoints[0].pose.orientation) == pytest.approx(
        0.0, abs=1e-6,
    )
    # sub-path 1: [ROTATE@5(yaw=-π/2), MOVE 2]
    assert subs[1].reverse is True  # 이전 mode 유지
    assert [w.action for w in subs[1].waypoints] == [1, 0]
    assert [w.node_id for w in subs[1].waypoints] == ['5_rotate', '2']
    assert _quat_to_yaw(subs[1].waypoints[0].pose.orientation) == pytest.approx(
        -math.pi / 2, abs=1e-6,
    )


def test_corner_forward_splits_into_two_sub_paths():
    """90° 코너 forward (mode 동일): 2 sub-paths, 모두 reverse=False."""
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
    subs, _ = translate_order_to_sub_paths(order)
    assert len(subs) == 2
    assert subs[0].reverse is False
    assert subs[1].reverse is False
    # sub-path 1 코너 ROTATE target = +Y forward = π/2
    assert _quat_to_yaw(subs[1].waypoints[0].pose.orientation) == pytest.approx(
        math.pi / 2, abs=1e-6,
    )


# ─── B-3 핵심: mid-path mode-aware ───

def test_mid_path_mode_change_sub_path_reverse_per_mode():
    """task 11 시나리오: edge 별 mode 다를 때 sub-path 별 reverse 가 정확.

    6 (0,0) -[reverse]→ 5 (-0.875,0) -[forward]→ 2 (-0.875,0.875) -[forward 유지]→ 3 (0,0.875).
    예상 sub-paths (3):
      sub-path 0: reverse=True  [ROTATE@start(yaw=0), MOVE 6, MOVE 5]
      sub-path 1: reverse=False [ROTATE@5(yaw=π/2),   MOVE 2]
      sub-path 2: reverse=False [ROTATE@2(yaw=0),     MOVE 3]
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
            _edge('5_2', 4, '5', '2', mode='forward'),
            _edge('2_3', 6, '2', '3'),  # mode 없음 → 이전 forward 유지
        ],
    )
    subs, _ = translate_order_to_sub_paths(order)
    assert len(subs) == 3

    # sub-path 0: reverse 첫 segment, 페어 정면 +X (= -X + π)
    assert subs[0].reverse is True
    assert [w.node_id for w in subs[0].waypoints] == [
        '6_start_rotate', '6', '5',
    ]
    assert _quat_to_yaw(subs[0].waypoints[0].pose.orientation) == pytest.approx(
        0.0, abs=1e-6,
    )

    # sub-path 1: forward, 페어 정면 +Y (= segment_dir)
    assert subs[1].reverse is False
    assert [w.node_id for w in subs[1].waypoints] == ['5_rotate', '2']
    assert _quat_to_yaw(subs[1].waypoints[0].pose.orientation) == pytest.approx(
        math.pi / 2, abs=1e-6,
    )

    # sub-path 2: forward 유지, 페어 정면 +X (= segment_dir)
    assert subs[2].reverse is False
    assert [w.node_id for w in subs[2].waypoints] == ['2_rotate', '3']
    assert _quat_to_yaw(subs[2].waypoints[0].pose.orientation) == pytest.approx(
        0.0, abs=1e-6,
    )


def test_mid_path_inherit_previous_mode_when_no_setMotionMode():
    """edge 에 setMotionMode 없으면 이전 edge mode 유지 (BE 정책 일치).

    6 → 5 (reverse) → 2 (생략) → 3 (생략): 모두 reverse.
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
            _edge('2_3', 6, '2', '3'),
        ],
    )
    subs, _ = translate_order_to_sub_paths(order)
    # 3 코너에서 sub-path 분할되지만 mode 는 모두 reverse 유지
    assert len(subs) == 3
    assert all(s.reverse is True for s in subs)


def test_all_sub_paths_share_same_order_id():
    """STATE_ARRIVED matching 호환: 모든 sub-path 가 원본 orderId 유지."""
    order = _make_order(
        order_id='mock-test-7',
        nodes=[
            _node('6', 1, 0.0, 0.0),
            _node('5', 3, -0.875, 0.0),
            _node('2', 5, -0.875, 0.875),
        ],
        edges=[
            _edge('6_5', 2, '6', '5', mode='reverse'),
            _edge('5_2', 4, '5', '2', mode='forward'),
        ],
    )
    subs, _ = translate_order_to_sub_paths(order)
    assert len(subs) == 2
    assert all(s.order_id == 'mock-test-7' for s in subs)


# ─── 시뮬 spawn yaw=-π/2 호환 케이스 ───

def test_sim_first_segment_plus_y_reverse_matches_spawn_yaw():
    """시뮬 spawn yaw=-π/2 와 호환되려면 first segment 가 +Y reverse 여야.

    그 경우 시작 ROTATE target = π/2 + π = -π/2 → spawn 과 일치 → noop.
    """
    order = _make_order(
        nodes=[_node('a', 1, 0.0, 0.0), _node('b', 3, 0.0, 0.875)],
        edges=[_edge('a_b', 2, 'a', 'b', mode='reverse')],
    )
    subs, _ = translate_order_to_sub_paths(order)
    assert _quat_to_yaw(subs[0].waypoints[0].pose.orientation) == pytest.approx(
        -math.pi / 2, abs=1e-6,
    )


# ─── default mode ───

def test_default_mode_when_no_setMotionMode():
    """첫 edge 에 setMotionMode 없으면 default REVERSE."""
    order = _make_order(
        nodes=[_node('a', 1, 0.0, 0.0), _node('b', 3, 1.0, 0.0)],
        edges=[_edge('a_b', 2, 'a', 'b')],
    )
    subs, _ = translate_order_to_sub_paths(order)
    assert subs[0].reverse is True


# ─── 방어 케이스 ───

def test_empty_nodes_returns_empty_sub_path():
    """nodes 없으면 빈 sub-path 1 개 (방어)."""
    order = _make_order(task_type='move', nodes=[], edges=[])
    subs, is_move = translate_order_to_sub_paths(order)
    assert is_move is True
    assert len(subs) == 1
    assert len(subs[0].waypoints) == 0


def test_single_node_no_edges_returns_empty_sub_path():
    """nodes 1 개에 edges 없으면 빈 sub-path 1 개."""
    order = _make_order(
        task_type='move',
        nodes=[_node('a', 1, 0.0, 0.0)],
        edges=[],
    )
    subs, _ = translate_order_to_sub_paths(order)
    assert len(subs) == 1
    assert len(subs[0].waypoints) == 0
