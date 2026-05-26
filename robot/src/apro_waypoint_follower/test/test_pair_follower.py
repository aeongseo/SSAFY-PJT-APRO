import math

import pytest

from apro_waypoint_follower.apro_pair_follower import (
    compute_pair_follower_cmd,
    compute_pair_rotation_cmd,
)


def test_zero_error_zero_ff_returns_zero():
    """ADR-0018: 정확한 상대 위치 + leader 정지 → follower cmd 모두 0."""
    vx, vy, omega = compute_pair_follower_cmd(
        self_pose=(-0.45, 0, 0),    # leader 본체 -X 방향 0.45m
        leader_pose=(0, 0, 0),
        leader_cmd_vel=(0, 0, 0),
        offset=0.45, k_lin=1.5, k_ang=1.5,
        max_lin=0.5, max_ang=1.5,
    )
    assert vx == pytest.approx(0.0)
    assert vy == pytest.approx(0.0)
    assert omega == pytest.approx(0.0)


def test_zero_error_nonzero_ff_returns_ff():
    """ADR-0018: 오차 0 + leader 전진 → follower cmd = leader ff (P=0이라 ff만)."""
    vx, vy, omega = compute_pair_follower_cmd(
        self_pose=(-0.45, 0, 0),
        leader_pose=(0, 0, 0),
        leader_cmd_vel=(0.2, 0, 0),    # leader forward
        offset=0.45, k_lin=1.5, k_ang=1.5,
        max_lin=0.5, max_ang=1.5,
    )
    assert vx == pytest.approx(0.2)
    assert vy == pytest.approx(0.0)
    assert omega == pytest.approx(0.0)


def test_position_error_returns_p_correction():
    """ADR-0018: leader 정지 + follower 0.1m 더 멀리 → P 보정 (앞쪽 vx)."""
    vx, vy, omega = compute_pair_follower_cmd(
        self_pose=(-0.55, 0, 0),    # 목표 -0.45보다 0.1m 더 멀리
        leader_pose=(0, 0, 0),
        leader_cmd_vel=(0, 0, 0),
        offset=0.45, k_lin=2.0, k_ang=1.5,
        max_lin=0.5, max_ang=1.5,
    )
    # err_x_body = +0.1 (앞쪽으로 가야 함), vx = K*err = 2.0*0.1 = 0.2
    assert vx == pytest.approx(0.2)


def test_ff_plus_p_combined():
    """ADR-0018: ff + P 결합. leader 전진 + follower가 약간 멀리."""
    vx, vy, omega = compute_pair_follower_cmd(
        self_pose=(-0.55, 0, 0),
        leader_pose=(0, 0, 0),
        leader_cmd_vel=(0.3, 0, 0),
        offset=0.45, k_lin=2.0, k_ang=1.5,
        max_lin=0.5, max_ang=1.5,
    )
    # vx = ff(0.3) + K*err(0.2) = 0.5
    assert vx == pytest.approx(0.5)


def test_clamp_max_velocity():
    """ADR-0018: ff + P 합이 max 초과 시 클램프."""
    vx, vy, omega = compute_pair_follower_cmd(
        self_pose=(-1.0, 0, 0),    # 0.55m 오차
        leader_pose=(0, 0, 0),
        leader_cmd_vel=(0.3, 0, 0),
        offset=0.45, k_lin=2.0, k_ang=1.5,
        max_lin=0.5, max_ang=1.5,
    )
    # vx = ff(0.3) + K*0.55 = 1.4 → clamp to max_lin=0.5
    assert vx == pytest.approx(0.5)


def test_yaw_error_p_correction():
    """ADR-0018: leader yaw 45° + follower yaw 0° → omega P 보정."""
    vx, vy, omega = compute_pair_follower_cmd(
        self_pose=(-0.45, 0, 0),
        leader_pose=(0, 0, math.pi / 4),    # leader 45도 회전
        leader_cmd_vel=(0, 0, 0),
        offset=0.45, k_lin=1.5, k_ang=2.0,
        max_lin=0.5, max_ang=1.5,
    )
    # yaw_err = π/4. K*yaw_err = 2.0*π/4 ≈ 1.57 → clamp to max_ang=1.5
    assert omega == pytest.approx(1.5)


def test_lateral_error_returns_vy_correction():
    """ADR-0018: 메카넘 vy로 측면 오차 보정."""
    vx, vy, omega = compute_pair_follower_cmd(
        self_pose=(-0.45, 0.1, 0),    # +Y로 0.1m 떨어짐
        leader_pose=(0, 0, 0),
        leader_cmd_vel=(0, 0, 0),
        offset=0.45, k_lin=2.0, k_ang=1.5,
        max_lin=0.5, max_ang=1.5,
    )
    # err_y_body = -0.1 (좌측으로 0.1m, body frame 기준 -Y로 보정)
    assert vy == pytest.approx(-0.2)


def test_rotation_zero_error_returns_done():
    """ADR-0019 v2: 목표 yaw 도달 시 done=True, cmd=0."""
    vx, vy, omega, done = compute_pair_rotation_cmd(
        current_pose=(1.5, 0, 0), rotation_center=(1.5, 0),
        target_yaw=0.0, rotation_omega=0.5, yaw_tolerance=0.035,
    )
    assert vx == pytest.approx(0.0)
    assert vy == pytest.approx(0.0)
    assert omega == pytest.approx(0.0)
    assert done is True


def test_rotation_at_center_returns_no_translation():
    """ADR-0019 v2: robot이 회전축 위에 있으면 vx=vy=0, omega만."""
    vx, vy, omega, done = compute_pair_rotation_cmd(
        current_pose=(1.5, 0, 0),
        rotation_center=(1.5, 0),    # robot이 정확히 회전축 위
        target_yaw=math.pi / 2, rotation_omega=0.5, yaw_tolerance=0.035,
    )
    assert vx == pytest.approx(0.0)
    assert vy == pytest.approx(0.0)
    assert omega == pytest.approx(0.5)
    assert done is False


def test_rotation_offset_x_positive_yaw():
    """ADR-0019 v2: robot이 회전축 +X 0.225m + 양의 yaw_err → vy=+0.1125 (반시계 접선)."""
    vx, vy, omega, done = compute_pair_rotation_cmd(
        current_pose=(1.725, 0, 0),    # 회전축 +X 0.225m
        rotation_center=(1.5, 0),
        target_yaw=math.pi / 2, rotation_omega=0.5, yaw_tolerance=0.035,
    )
    # r=(0.225, 0). v_world=omega·(-ry, rx)=(0, 0.5·0.225). yawL=0이라 body=world
    assert vx == pytest.approx(0.0)
    assert vy == pytest.approx(0.225 * 0.5)
    assert omega == pytest.approx(0.5)


def test_rotation_offset_negative_x_positive_yaw():
    """ADR-0019 v2: robot이 회전축 -X 0.225m → vy=-0.1125 (반대편 접선)."""
    vx, vy, omega, done = compute_pair_rotation_cmd(
        current_pose=(1.275, 0, 0),    # 회전축 -X 0.225m (follower 위치)
        rotation_center=(1.5, 0),
        target_yaw=math.pi / 2, rotation_omega=0.5, yaw_tolerance=0.035,
    )
    # r=(-0.225, 0). v_world=omega·(0, -0.225). vy_body=-0.5·0.225=-0.1125
    assert vx == pytest.approx(0.0)
    assert vy == pytest.approx(-0.225 * 0.5)
    assert omega == pytest.approx(0.5)


def test_rotation_negative_yaw_error():
    """ADR-0019 v2: 음의 yaw_err → omega 음수, leader vy도 부호 반대."""
    vx, vy, omega, done = compute_pair_rotation_cmd(
        current_pose=(1.725, 0, 0),
        rotation_center=(1.5, 0),
        target_yaw=-math.pi / 2, rotation_omega=0.5, yaw_tolerance=0.035,
    )
    assert vy == pytest.approx(-0.225 * 0.5)
    assert omega == pytest.approx(-0.5)
    assert done is False


def test_rotation_normalizes_angle():
    """ADR-0019 v2: 180° 이상 회전 시 짧은 방향 (normalize_angle)."""
    vx, vy, omega, done = compute_pair_rotation_cmd(
        current_pose=(1.725, 0, 0),
        rotation_center=(1.5, 0),
        target_yaw=3 * math.pi / 2, rotation_omega=0.5, yaw_tolerance=0.035,
    )
    # normalized yaw_err = -π/2 → omega 음수
    assert omega == pytest.approx(-0.5)
