"""APRO CAN bridge launch — can_bridge_node + wheel_odom_node (ADR-0021).

Usage:
    ros2 launch apro_can_bridge can_bridge.launch.py
    ros2 launch apro_can_bridge can_bridge.launch.py can_channel:=vcan0   # WSL2 단위 테스트
"""
import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    pkg_share = get_package_share_directory('apro_can_bridge')
    params_file = os.path.join(pkg_share, 'config', 'can_params.yaml')

    can_channel = LaunchConfiguration('can_channel', default='can0')

    return LaunchDescription([
        DeclareLaunchArgument(
            'can_channel', default_value='can0',
            description='SocketCAN channel (can0 on RPi5, vcan0 on WSL2 test)',
        ),

        Node(
            package='apro_can_bridge',
            executable='can_bridge_node',
            name='can_bridge_node',
            parameters=[params_file, {'can_channel': can_channel}],
            output='screen',
        ),

        Node(
            package='apro_can_bridge',
            executable='wheel_odom_node',
            name='wheel_odom_node',
            parameters=[params_file],
            output='screen',
        ),
    ])
