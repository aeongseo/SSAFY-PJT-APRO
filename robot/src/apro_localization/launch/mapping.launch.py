"""APRO mapping launch — RPLiDAR C1 + Cartographer + wheel encoder odometry.

Phase 2 (S14P31A109-299): 휠 엔코더 odometry 를 Cartographer motion prior 로 통합.
이전 Phase 1 의 LiDAR-only Cartographer 가 작은 환경(2.25×2.6m)에서 motion 추적
실패하던 문제 보강.

데이터 흐름:
  STM32 0x200 (4륜 omega rad/s × 100)
    → CAN
    → can_bridge_node (별도 실행) → /wheel_omega
    → wheel_odom_node → /odom (Odometry, twist+pose)
    → Cartographer (motion prior) + LiDAR scan-matching

TF 책임 (충돌 방지):
  - Cartographer: map → odom → base_link 모두 발행 (provide_odom_frame=true)
  - wheel_odom_node: /odom 토픽만 발행, TF 는 끔 (publish_tf=false override)
  - static_tf_base_to_laser: base_link → laser (LiDAR 10cm 위)

사전 조건:
  - can_bridge_node 가 별도 터미널에서 실행 중이어야 함 (/wheel_omega 발행 source)
    예: ros2 run apro_can_bridge can_bridge_node --ros-args --params-file <can_params.yaml>

Usage:
    ros2 launch apro_localization mapping.launch.py
    ros2 launch apro_localization mapping.launch.py serial_port:=/dev/ttyUSB1
"""
import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    pkg_share = get_package_share_directory('apro_localization')
    sllidar_share = get_package_share_directory('sllidar_ros2')
    can_bridge_share = get_package_share_directory('apro_can_bridge')

    serial_port = LaunchConfiguration('serial_port', default='/dev/ttyUSB0')
    config_dir = os.path.join(pkg_share, 'config')
    can_params = os.path.join(can_bridge_share, 'config', 'can_params.yaml')

    return LaunchDescription([
        DeclareLaunchArgument(
            'serial_port', default_value='/dev/ttyUSB0',
            description='RPLiDAR serial port',
        ),

        # 1) RPLiDAR C1 driver
        IncludeLaunchDescription(
            PythonLaunchDescriptionSource(
                os.path.join(sllidar_share, 'launch', 'sllidar_c1_launch.py')
            ),
            launch_arguments={'serial_port': serial_port}.items(),
        ),

        # 2) Static TF: base_link -> laser (LiDAR mounted 10cm above base_link)
        Node(
            package='tf2_ros',
            executable='static_transform_publisher',
            name='static_tf_base_to_laser',
            arguments=['0', '0', '0.1', '0', '0', '0', 'base_link', 'laser'],
        ),

        # 3) wheel_odom_node — /wheel_omega → /odom (motion prior, TF 는 끔)
        #    Cartographer 가 odom TF 책임지므로 publish_tf=False override.
        Node(
            package='apro_can_bridge',
            executable='wheel_odom_node',
            name='wheel_odom_node',
            parameters=[can_params, {'publish_tf': False}],
            output='screen',
        ),

        # 4) Cartographer — map/odom/base_link TF + scan-matching SLAM + wheel odom prior
        Node(
            package='cartographer_ros',
            executable='cartographer_node',
            name='cartographer_node',
            parameters=[{'use_sim_time': False}],
            arguments=[
                '-configuration_directory', config_dir,
                '-configuration_basename', 'cartographer_rplidar_c1.lua',
            ],
            remappings=[('scan', '/scan'), ('odom', '/odom')],
            output='screen',
        ),

        # 5) Occupancy grid — Cartographer submaps -> /map (5cm/pixel)
        Node(
            package='cartographer_ros',
            executable='cartographer_occupancy_grid_node',
            name='cartographer_occupancy_grid_node',
            parameters=[
                {'use_sim_time': False},
                {'resolution': 0.05},
                {'publish_period_sec': 1.0},
            ],
            output='screen',
        ),
    ])
