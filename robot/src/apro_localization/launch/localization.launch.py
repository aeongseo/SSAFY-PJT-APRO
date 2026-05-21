"""APRO localization launch — nav2_map_server + nav2_amcl + lifecycle manager.

데이터 흐름:
  RPLiDAR /scan + wheel_odom_node /odom → amcl → map → odom TF
                                              → /amcl_pose (follower_node 소비)

사전 조건:
  - can_bridge_node + wheel_odom_node 가 /odom 발행 중
  - RPLiDAR 가 /scan 발행 중
  - maps/demo_map.{pgm,yaml} 존재

Usage:
  ros2 launch apro_localization localization.launch.py
  ros2 launch apro_localization localization.launch.py map:=/path/to/map.yaml
"""
import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    pkg_share = get_package_share_directory('apro_localization')
    default_map = os.path.join(pkg_share, 'maps', 'demo_map.yaml')

    map_yaml = LaunchConfiguration('map', default=default_map)
    use_sim_time = LaunchConfiguration('use_sim_time', default='false')

    map_server = Node(
        package='nav2_map_server',
        executable='map_server',
        name='map_server',
        output='screen',
        parameters=[{
            'yaml_filename': map_yaml,
            'use_sim_time': use_sim_time,
            'frame_id': 'map',
        }],
    )

    amcl = Node(
        package='nav2_amcl',
        executable='amcl',
        name='amcl',
        output='screen',
        parameters=[{
            'use_sim_time': use_sim_time,
            'scan_topic': 'scan',
            'odom_frame_id': 'odom',
            'base_frame_id': 'base_link',
            'global_frame_id': 'map',
            'set_initial_pose': True,
            'initial_pose.x': 0.0,
            'initial_pose.y': 0.0,
            'initial_pose.z': 0.0,
            'initial_pose.yaw': 0.0,
            'min_particles': 200,
            'max_particles': 2000,
            'transform_tolerance': 1.0,
            'laser_model_type': 'likelihood_field',
            # 메카넘은 omni-directional, 차동구동 모델 부정확.
            'robot_model_type': 'nav2_amcl::OmniMotionModel',
        }],
    )

    lifecycle_manager = Node(
        package='nav2_lifecycle_manager',
        executable='lifecycle_manager',
        name='lifecycle_manager_localization',
        output='screen',
        parameters=[{
            'use_sim_time': use_sim_time,
            'autostart': True,
            'node_names': ['map_server', 'amcl'],
        }],
    )

    return LaunchDescription([
        DeclareLaunchArgument(
            'map', default_value=default_map,
            description='Path to map yaml',
        ),
        DeclareLaunchArgument(
            'use_sim_time', default_value='false',
            description='Use simulation clock',
        ),
        map_server,
        amcl,
        lifecycle_manager,
    ])
