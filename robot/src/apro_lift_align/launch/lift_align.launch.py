"""apro_lift_align 단독 launch.

usage:
  ros2 launch apro_lift_align lift_align.launch.py
  ros2 launch apro_lift_align lift_align.launch.py timeout_s:=8.0
"""
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument('timeout_s', default_value='5.0'),
        DeclareLaunchArgument('tol_dx', default_value='0.01'),
        DeclareLaunchArgument('tol_dy', default_value='0.01'),
        DeclareLaunchArgument('tol_dtheta_deg', default_value='2.0'),

        Node(
            package='apro_lift_align', executable='lift_align_node',
            name='lift_align_node',
            output='screen',
            parameters=[{
                'timeout_s': LaunchConfiguration('timeout_s'),
                'tol_dx': LaunchConfiguration('tol_dx'),
                'tol_dy': LaunchConfiguration('tol_dy'),
                'tol_dtheta_deg': LaunchConfiguration('tol_dtheta_deg'),
            }],
        ),
    ])
