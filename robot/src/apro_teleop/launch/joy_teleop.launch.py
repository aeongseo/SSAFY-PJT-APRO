"""Xbox 360 joy_node + joy_teleop_node 통합 launch (SLAM mapping 용).

사용:
  ros2 launch apro_teleop joy_teleop.launch.py
  ros2 launch apro_teleop joy_teleop.launch.py max_linear_vx:=0.5 max_angular_z:=1.5
"""
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument('max_linear_vx', default_value='0.3'),
        DeclareLaunchArgument('max_linear_vy', default_value='0.3'),
        DeclareLaunchArgument('max_angular_z', default_value='1.0'),
        DeclareLaunchArgument('deadzone', default_value='0.1'),

        Node(
            package='joy', executable='joy_node', name='joy_node',
            parameters=[{
                'device_id': 0,
                'deadzone': 0.05,
                'autorepeat_rate': 20.0,
            }],
        ),
        Node(
            package='apro_teleop', executable='joy_teleop_node',
            name='joy_teleop_node',
            output='screen',
            parameters=[{
                'max_linear_vx': LaunchConfiguration('max_linear_vx'),
                'max_linear_vy': LaunchConfiguration('max_linear_vy'),
                'max_angular_z': LaunchConfiguration('max_angular_z'),
                'deadzone': LaunchConfiguration('deadzone'),
            }],
        ),
    ])
