"""apro_scan_mask 단독 launch.

usage:
  ros2 launch apro_scan_mask scan_mask.launch.py
  ros2 launch apro_scan_mask scan_mask.launch.py mask_left_deg_halfwidth:=30.0

AMCL launch에서 /scan -> /scan_masked remap 필요 (별도 적용).
"""
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument('mask_left_deg_center', default_value='90.0'),
        DeclareLaunchArgument('mask_left_deg_halfwidth', default_value='25.0'),
        DeclareLaunchArgument('mask_right_deg_center', default_value='-90.0'),
        DeclareLaunchArgument('mask_right_deg_halfwidth', default_value='25.0'),

        Node(
            package='apro_scan_mask', executable='scan_mask_node',
            name='scan_mask_node',
            output='screen',
            parameters=[{
                'mask_left_deg_center':
                    LaunchConfiguration('mask_left_deg_center'),
                'mask_left_deg_halfwidth':
                    LaunchConfiguration('mask_left_deg_halfwidth'),
                'mask_right_deg_center':
                    LaunchConfiguration('mask_right_deg_center'),
                'mask_right_deg_halfwidth':
                    LaunchConfiguration('mask_right_deg_halfwidth'),
            }],
        ),
    ])
