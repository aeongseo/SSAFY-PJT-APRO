import math

import pytest

from apro_waypoint_follower.pure_pursuit import (
    compute_angular_velocity,
    find_lookahead_point_on_path,
    path_cross_track_error,
)


def test_lookahead_on_path_at_segment_midpoint():
    """직선 path 중간 robot. lookahead = robot에서 path 따라 lookahead_distance 진행한 점."""
    waypoints = [(0, 0), (1, 0), (2, 0)]
    pt = find_lookahead_point_on_path((0.5, 0), waypoints, 0.4)
    assert pt[0] == pytest.approx(0.9)
    assert pt[1] == pytest.approx(0.0)


def test_lookahead_on_path_off_path():
    """robot이 path 외부에 있으면 가장 가까운 segment의 투영점에서 진행."""
    waypoints = [(0, 0), (1, 0), (2, 0)]
    pt = find_lookahead_point_on_path((0.5, 0.3), waypoints, 0.4)
    assert pt[0] == pytest.approx(0.9)
    assert pt[1] == pytest.approx(0.0)


def test_lookahead_on_path_crosses_segment_boundary():
    """ADR-0016 회귀: lookahead가 다음 segment로 보간되며 넘어가는 코너 처리."""
    waypoints = [(0, 0), (1, 0), (1, 1)]
    pt = find_lookahead_point_on_path((0.8, 0), waypoints, 0.4)
    assert pt[0] == pytest.approx(1.0)
    assert pt[1] == pytest.approx(0.2)


def test_lookahead_on_path_falls_back_to_last():
    """path 끝까지 lookahead distance 못 채우면 마지막 waypoint."""
    waypoints = [(0, 0), (0.1, 0), (0.2, 0)]
    pt = find_lookahead_point_on_path((0, 0), waypoints, 1.0)
    assert pt == (0.2, 0)


def test_lookahead_on_path_empty():
    assert find_lookahead_point_on_path((1, 1), [], 0.4) is None


def test_lookahead_on_path_single_waypoint():
    assert find_lookahead_point_on_path((0, 0), [(3, 4)], 0.4) == (3, 4)


def test_omega_zero_when_target_ahead():
    omega = compute_angular_velocity(
        robot_xy=(0, 0), robot_yaw=0.0,
        lookahead_xy=(0.4, 0), vx=0.2, lookahead_distance=0.4,
    )
    assert omega == pytest.approx(0.0)


def test_omega_positive_for_left_curve():
    omega = compute_angular_velocity(
        robot_xy=(0, 0), robot_yaw=0.0,
        lookahead_xy=(0.4, 0.4), vx=0.2, lookahead_distance=0.4,
    )
    expected = 2 * 0.2 * math.sin(math.pi / 4) / 0.4
    assert omega == pytest.approx(expected)


def test_omega_arc_perpendicular():
    omega = compute_angular_velocity(
        robot_xy=(0, 0), robot_yaw=0.0,
        lookahead_xy=(0, 0.4), vx=0.2, lookahead_distance=0.4,
    )
    expected = 2 * 0.2 / 0.4
    assert omega == pytest.approx(expected)


def test_path_cte_on_first_segment():
    waypoints = [(0, 0), (1, 0), (2, 0), (2, 1), (2, 2)]
    assert path_cross_track_error((0.5, 0), waypoints) == pytest.approx(0.0)


def test_path_cte_on_second_segment_regression():
    """ADR-0015 회귀 방지: 단일 segment 기준이면 0.5지만 multi-segment min은 0."""
    waypoints = [(0, 0), (1, 0), (2, 0), (2, 1), (2, 2)]
    assert path_cross_track_error((1.5, 0), waypoints) == pytest.approx(0.0)


def test_path_cte_robot_off_path():
    waypoints = [(0, 0), (1, 0), (2, 0), (2, 1), (2, 2)]
    assert path_cross_track_error((1, 0.3), waypoints) == pytest.approx(0.3)


def test_path_cte_corner_inner():
    """90도 코너 안쪽 robot — 가장 가까운 segment 거리."""
    waypoints = [(0, 0), (1, 0), (2, 0), (2, 1), (2, 2)]
    assert path_cross_track_error((1.7, 0.3), waypoints) == pytest.approx(0.3)


def test_path_cte_empty_waypoints():
    assert path_cross_track_error((1, 2), []) == 0.0


def test_path_cte_single_waypoint():
    assert path_cross_track_error((0, 0), [(3, 4)]) == pytest.approx(5.0)


def test_omega_reverse_straight():
    """ADR-0017 Reverse mode 직선: lookahead가 robot 본체 뒤쪽이면 ω = 0 (sin(π) = 0)."""
    omega = compute_angular_velocity(
        robot_xy=(0, 0), robot_yaw=0.0,
        lookahead_xy=(-0.4, 0), vx=-0.2, lookahead_distance=0.4,
    )
    assert omega == pytest.approx(0.0)


def test_omega_reverse_curve():
    """ADR-0017 Reverse mode 곡선: vx 음수 → ω 부호 반전 (forward와 반대)."""
    omega = compute_angular_velocity(
        robot_xy=(0, 0), robot_yaw=0.0,
        lookahead_xy=(-0.4, 0.4), vx=-0.2, lookahead_distance=0.4,
    )
    expected = 2 * (-0.2) * math.sin(3 * math.pi / 4) / 0.4
    assert omega == pytest.approx(expected)
