"""APRO robot common bringup — 두 로봇 (leader/follower) 모두 공통 (S14P31A109-306).

포함 노드:
  1. can_bridge_node + wheel_odom_node (apro_can_bridge)
  2. RPLiDAR C1 driver (sllidar_ros2)
  3. static TF base_link -> laser
  4. localization (nav2_map_server + nav2_amcl + lifecycle manager)

사전 조건:
  - can0 인터페이스가 이미 up 상태 (systemd apro-can-setup.service 가 보장)
  - 빌드된 install/setup.bash 가 source 된 상태
"""
import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    can_bridge_share = get_package_share_directory('apro_can_bridge')
    localization_share = get_package_share_directory('apro_localization')
    sllidar_share = get_package_share_directory('sllidar_ros2')

    serial_port = LaunchConfiguration('serial_port', default='/dev/ttyUSB0')
    map_yaml = LaunchConfiguration(
        'map',
        default=os.path.join(localization_share, 'maps', 'demo_map.yaml'),
    )

    return LaunchDescription([
        DeclareLaunchArgument(
            'serial_port', default_value='/dev/ttyUSB0',
            description='RPLiDAR serial port',
        ),
        DeclareLaunchArgument(
            'map',
            default_value=os.path.join(
                localization_share, 'maps', 'demo_map.yaml'),
            description='Path to map yaml',
        ),

        # 1) CAN bridge + wheel odom
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(
                os.path.join(can_bridge_share, 'launch', 'can_bridge.launch.py')
            ),
        ),

        # 2) RPLiDAR C1 driver
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(
                os.path.join(sllidar_share, 'launch', 'sllidar_c1_launch.py')
            ),
            launch_arguments={'serial_port': serial_port}.items(),
        ),

        # 3) Static TF: base_link -> laser (LiDAR 10cm 위)
        Node(
            package='tf2_ros',
            executable='static_transform_publisher',
            name='static_tf_base_to_laser',
            arguments=['0', '0', '0.1', '0', '0', '0', 'base_link', 'laser'],
        ),

        # 4) Localization (map_server + amcl + lifecycle manager)
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(
                os.path.join(
                    localization_share, 'launch', 'localization.launch.py')
            ),
            launch_arguments={'map': map_yaml}.items(),
        ),
    ])
