-- Cartographer Configuration for APRO PoC (RPLiDAR C1).
--
-- Phase 2 (S14P31A109-299): LiDAR + 휠 엔코더 odometry (motion prior).
--   - use_pose_extrapolator = true → Cartographer 자체 motion 예측 (보조)
--   - use_odometry = true           → wheel_odom_node /odom 을 motion prior 로 사용
--   - provide_odom_frame = true     → Cartographer 가 map→odom→base_link TF 책임
--                                     (wheel_odom_node 의 publish_tf=false 와 일관)
--
-- Phase 3 (AprilTag landmark): use_landmarks = true + tag_to_landmark 노드 추가.
--
-- 기반: S14P11A401/slam_mapping/config/ydlidar_2d.lua (RC카 검증된 값)
-- 변경: max/min_range를 RPLiDAR C1 spec으로 (16m / 0.05m).

include "map_builder.lua"
include "trajectory_builder.lua"

options = {
  map_builder = MAP_BUILDER,
  trajectory_builder = TRAJECTORY_BUILDER,

  -- Frame 설정
  map_frame = "map",
  tracking_frame = "base_link",
  published_frame = "base_link",
  odom_frame = "odom",

  -- Cartographer가 map -> odom -> base_link TF 모두 관리
  provide_odom_frame = true,
  publish_frame_projected_to_2d = true,
  use_pose_extrapolator = true,

  -- Sensor 사용 (Phase 2: LiDAR + wheel encoder odometry)
  use_odometry = true,
  use_nav_sat = false,
  use_landmarks = false,

  -- LiDAR 설정
  num_laser_scans = 1,
  num_multi_echo_laser_scans = 0,
  num_subdivisions_per_laser_scan = 1,
  num_point_clouds = 0,

  -- TF lookup 여유
  lookup_transform_timeout_sec = 1.0,

  -- 퍼블리시 주기
  submap_publish_period_sec = 0.3,
  pose_publish_period_sec = 5e-3,
  trajectory_publish_period_sec = 30e-3,

  -- 샘플링
  rangefinder_sampling_ratio = 1.0,
  odometry_sampling_ratio = 1.0,
  fixed_frame_pose_sampling_ratio = 1.0,
  imu_sampling_ratio = 1.0,
  landmarks_sampling_ratio = 1.0,
}

-- 2D SLAM
MAP_BUILDER.use_trajectory_builder_2d = true
MAP_BUILDER.num_background_threads = 4

-- 2D Trajectory Builder
TRAJECTORY_BUILDER_2D.use_imu_data = false
TRAJECTORY_BUILDER_2D.min_range = 0.05      -- RPLiDAR C1 spec
TRAJECTORY_BUILDER_2D.max_range = 16.0      -- RPLiDAR C1 spec
TRAJECTORY_BUILDER_2D.missing_data_ray_length = 3.0
TRAJECTORY_BUILDER_2D.num_accumulated_range_data = 1   -- 10Hz면 1로 충분

-- Real-time correlative scan matcher — 큰 search window로 motion 추적 강화
TRAJECTORY_BUILDER_2D.use_online_correlative_scan_matching = true
TRAJECTORY_BUILDER_2D.real_time_correlative_scan_matcher.linear_search_window = 0.5
TRAJECTORY_BUILDER_2D.real_time_correlative_scan_matcher.angular_search_window = math.rad(60.)
TRAJECTORY_BUILDER_2D.real_time_correlative_scan_matcher.translation_delta_cost_weight = 1e-2
TRAJECTORY_BUILDER_2D.real_time_correlative_scan_matcher.rotation_delta_cost_weight = 1e-2

-- Ceres scan matcher
TRAJECTORY_BUILDER_2D.ceres_scan_matcher.occupied_space_weight = 10.0
TRAJECTORY_BUILDER_2D.ceres_scan_matcher.translation_weight = 1.0
TRAJECTORY_BUILDER_2D.ceres_scan_matcher.rotation_weight = 1.0

-- Submap (빠른 서브맵 완성으로 에러 누적 방지)
TRAJECTORY_BUILDER_2D.submaps.num_range_data = 45
TRAJECTORY_BUILDER_2D.submaps.grid_options_2d.resolution = 0.05

-- Motion filter (이동 시 빈번한 keyframe)
TRAJECTORY_BUILDER_2D.motion_filter.max_time_seconds = 0.5
TRAJECTORY_BUILDER_2D.motion_filter.max_distance_meters = 0.1
TRAJECTORY_BUILDER_2D.motion_filter.max_angle_radians = math.rad(5.)

-- Pose graph (loop closure)
POSE_GRAPH.optimization_problem.huber_scale = 1e1
POSE_GRAPH.optimize_every_n_nodes = 20
POSE_GRAPH.constraint_builder.min_score = 0.5
POSE_GRAPH.constraint_builder.global_localization_min_score = 0.55
POSE_GRAPH.constraint_builder.sampling_ratio = 0.3

return options
