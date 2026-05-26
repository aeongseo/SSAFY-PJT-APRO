import math


def euclidean_distance(p1, p2):
    """Return Euclidean distance between two (x, y) points."""
    return math.hypot(p2[0] - p1[0], p2[1] - p1[1])


def normalize_angle(theta):
    """Wrap angle to [-pi, pi]."""
    return math.atan2(math.sin(theta), math.cos(theta))


def quaternion_to_yaw(qx, qy, qz, qw):
    """Convert quaternion to yaw (Z-axis rotation) in radians."""
    siny_cosp = 2.0 * (qw * qz + qx * qy)
    cosy_cosp = 1.0 - 2.0 * (qy * qy + qz * qz)
    return math.atan2(siny_cosp, cosy_cosp)


def cross_track_error(point, seg_start, seg_end):
    """Return shortest distance from point to line segment."""
    px, py = point
    ax, ay = seg_start
    bx, by = seg_end
    abx, aby = bx - ax, by - ay
    apx, apy = px - ax, py - ay
    ab_sq = abx * abx + aby * aby
    if ab_sq < 1e-12:
        return math.hypot(apx, apy)
    t = max(0.0, min(1.0, (apx * abx + apy * aby) / ab_sq))
    cx, cy = ax + t * abx, ay + t * aby
    return math.hypot(px - cx, py - cy)
