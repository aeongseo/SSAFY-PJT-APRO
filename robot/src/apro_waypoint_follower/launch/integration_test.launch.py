import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch_ros.actions import Node


def generate_launch_description():
    config = os.path.join(
        get_package_share_directory('apro_waypoint_follower'),
        'config',
        'follower_params.yaml',
    )

    return LaunchDescription([
        Node(
            package='apro_waypoint_follower',
            executable='fake_pose_publisher',
            name='fake_pose_publisher',
            output='screen',
        ),
        Node(
            package='apro_waypoint_follower',
            executable='path_publisher',
            name='path_publisher',
            output='screen',
        ),
        Node(
            package='apro_waypoint_follower',
            executable='follower_node',
            name='apro_waypoint_follower',
            parameters=[config],
            output='screen',
        ),
    ])
