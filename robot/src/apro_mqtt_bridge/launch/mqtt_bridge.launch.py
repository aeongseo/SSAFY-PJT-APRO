"""APRO MQTT bridge launch — VDA5050 MQTT ↔ ROS2 (S14P31A109-118)."""
import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    pkg_share = get_package_share_directory('apro_mqtt_bridge')
    params_file = os.path.join(pkg_share, 'config', 'mqtt_params.yaml')

    broker_host = LaunchConfiguration('broker_host', default='k14a109.p.ssafy.io')
    robot_code = LaunchConfiguration('robot_code', default='robot1')

    return LaunchDescription([
        DeclareLaunchArgument('broker_host', default_value='k14a109.p.ssafy.io',
                              description='MQTT broker host'),
        DeclareLaunchArgument('robot_code', default_value='robot1',
                              description='Robot serial number (robot1 / robot2)'),

        Node(
            package='apro_mqtt_bridge',
            executable='mqtt_client_node',
            name='mqtt_client_node',
            parameters=[params_file, {
                'broker_host': broker_host,
                'robot_code': robot_code,
            }],
            output='screen',
        ),
    ])
