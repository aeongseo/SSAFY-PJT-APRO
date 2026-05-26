"""APRO follower robot bringup — robot2 (pi2.local) (S14P31A109-306).

포함:
  - robot_common (CAN, LiDAR, static TF, localization)
  - mqtt_client_node (robot_code=robot2)
  - apro_pair_follower — 페어 동기화 추종
"""
import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    bringup_share = get_package_share_directory('apro_bringup')
    follower_share = get_package_share_directory('apro_waypoint_follower')
    mqtt_share = get_package_share_directory('apro_mqtt_bridge')

    robot_code = LaunchConfiguration('robot_code', default='robot2')
    broker_host = LaunchConfiguration(
        'broker_host', default='k14a109.p.ssafy.io')

    follower_params = os.path.join(
        follower_share, 'config', 'follower_params.yaml')

    return LaunchDescription([
        DeclareLaunchArgument('robot_code', default_value='robot2'),
        DeclareLaunchArgument(
            'broker_host', default_value='k14a109.p.ssafy.io'),

        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(
                os.path.join(bringup_share, 'launch', 'robot_common.launch.py')
            ),
        ),

        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(
                os.path.join(mqtt_share, 'launch', 'mqtt_bridge.launch.py')
            ),
            launch_arguments={
                'robot_code': robot_code,
                'broker_host': broker_host,
            }.items(),
        ),

        Node(
            package='apro_waypoint_follower',
            executable='apro_pair_follower',
            name='apro_pair_follower',
            parameters=[follower_params],
            output='screen',
        ),
    ])
