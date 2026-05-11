import math

import pytest

from apro_waypoint_follower.geometry_utils import (
    cross_track_error,
    euclidean_distance,
    normalize_angle,
    quaternion_to_yaw,
)


def test_euclidean_distance():
    assert euclidean_distance((0, 0), (3, 4)) == pytest.approx(5.0)


def test_normalize_angle_within_range():
    assert normalize_angle(0.5) == pytest.approx(0.5)


def test_normalize_angle_wraps_above_pi():
    assert abs(normalize_angle(3 * math.pi)) == pytest.approx(math.pi)


def test_quaternion_identity_is_zero_yaw():
    assert quaternion_to_yaw(0, 0, 0, 1) == pytest.approx(0.0)


def test_quaternion_90deg_yaw():
    s = math.sin(math.pi / 4)
    c = math.cos(math.pi / 4)
    assert quaternion_to_yaw(0, 0, s, c) == pytest.approx(math.pi / 2)


def test_cross_track_error_on_segment():
    assert cross_track_error((1, 0), (0, 0), (2, 0)) == pytest.approx(0.0)


def test_cross_track_error_perpendicular():
    assert cross_track_error((1, 1), (0, 0), (2, 0)) == pytest.approx(1.0)
