"""APRO mapping launch — RPLiDAR C1 + Cartographer (RC카 검증된 패턴).

이전 시도들(slam_toolbox + fake_odom + rf2o 등)에서 매핑 누적 실패. 원인은
slam_toolbox가 외부 odom prior 의존도가 높은데 PoC 환경엔 신뢰할 prior 없음.
RC카 프로젝트(S14P11A401/slam_mapping)는 같은 환경에서 Cartographer로 잘 동작.

Cartographer 강점:
- provide_odom_frame = true → 자체 odom 발행 (외부 odom 노드 불필요)
- use_pose_extrapolator = true → motion 자체 예측
- 큰 scan-matcher search window (50cm + 60°) → motion 추적 강함
- 추후 운영 단계 senor fusion native 지원:
    use_odometry = true   (엔코더)
    use_landmarks = true  (AprilTag)

TF 트리:
  map (Cartographer)
    └── odom (Cartographer)
          └── base_link (Cartographer)
                └── laser (static, base_link 위 0.1m)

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

    serial_port = LaunchConfiguration('serial_port', default='/dev/ttyUSB0')
    config_dir = os.path.join(pkg_share, 'config')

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

        # 3) Cartographer — map/odom/base_link TF + scan-matching SLAM
        Node(
            package='cartographer_ros',
            executable='cartographer_node',
            name='cartographer_node',
            parameters=[{'use_sim_time': False}],
            arguments=[
                '-configuration_directory', config_dir,
                '-configuration_basename', 'cartographer_rplidar_c1.lua',
            ],
            remappings=[('scan', '/scan')],
            output='screen',
        ),

        # 4) Occupancy grid — Cartographer submaps -> /map (5cm/pixel)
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
