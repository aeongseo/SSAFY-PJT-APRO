import math

from .geometry_utils import cross_track_error, euclidean_distance, normalize_angle


def find_lookahead_point_on_path(robot_xy, waypoints_xy, lookahead_distance):
    """Find lookahead point by interpolating along path segments (ADR-0016).

    Project robot onto closest path segment, then walk forward along path
    by lookahead_distance to get a continuous lookahead point.
    """
    if not waypoints_xy:
        return None
    if len(waypoints_xy) == 1:
        return waypoints_xy[0]

    closest_seg_idx = 0
    closest_t = 0.0
    closest_dist = float('inf')
    for i in range(len(waypoints_xy) - 1):
        ax, ay = waypoints_xy[i]
        bx, by = waypoints_xy[i + 1]
        abx = bx - ax
        aby = by - ay
        ab_sq = abx * abx + aby * aby
        if ab_sq < 1e-12:
            continue
        t = ((robot_xy[0] - ax) * abx + (robot_xy[1] - ay) * aby) / ab_sq
        t = max(0.0, min(1.0, t))
        cx = ax + t * abx
        cy = ay + t * aby
        dist = math.hypot(robot_xy[0] - cx, robot_xy[1] - cy)
        if dist < closest_dist:
            closest_dist = dist
            closest_seg_idx = i
            closest_t = t

    ax, ay = waypoints_xy[closest_seg_idx]
    bx, by = waypoints_xy[closest_seg_idx + 1]
    abx = bx - ax
    aby = by - ay
    seg_len = math.hypot(abx, aby)
    remaining = lookahead_distance
    rest = (1.0 - closest_t) * seg_len
    if remaining <= rest:
        new_t = closest_t + remaining / seg_len
        return (ax + new_t * abx, ay + new_t * aby)

    remaining -= rest
    for j in range(closest_seg_idx + 1, len(waypoints_xy) - 1):
        ax, ay = waypoints_xy[j]
        bx, by = waypoints_xy[j + 1]
        abx = bx - ax
        aby = by - ay
        seg_len = math.hypot(abx, aby)
        if seg_len < 1e-12:
            continue
        if remaining <= seg_len:
            new_t = remaining / seg_len
            return (ax + new_t * abx, ay + new_t * aby)
        remaining -= seg_len

    return waypoints_xy[-1]


def compute_angular_velocity(robot_xy, robot_yaw, lookahead_xy, vx, lookahead_distance):
    """Pure Pursuit omega = 2 * vx * sin(alpha) / Ld (ADR-0014)."""
    dx = lookahead_xy[0] - robot_xy[0]
    dy = lookahead_xy[1] - robot_xy[1]
    alpha = normalize_angle(math.atan2(dy, dx) - robot_yaw)
    return 2.0 * vx * math.sin(alpha) / lookahead_distance


def path_cross_track_error(robot_xy, waypoints_xy):
    """Return the minimum cross-track error across all path segments (ADR-0015)."""
    if not waypoints_xy:
        return 0.0
    if len(waypoints_xy) == 1:
        return euclidean_distance(robot_xy, waypoints_xy[0])
    return min(
        cross_track_error(robot_xy, waypoints_xy[i], waypoints_xy[i + 1])
        for i in range(len(waypoints_xy) - 1)
    )
