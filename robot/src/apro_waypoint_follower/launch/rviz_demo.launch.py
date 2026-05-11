import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import GroupAction
from launch_ros.actions import Node, PushRosNamespace


def generate_launch_description():
    pkg = get_package_share_directory('apro_waypoint_follower')
    follower_config = os.path.join(pkg, 'config', 'follower_params.yaml')
    rviz_config = os.path.join(pkg, 'config', 'demo.rviz')

    robot1_group = GroupAction([
        PushRosNamespace('robot1'),
        Node(
            package='apro_waypoint_follower',
            executable='fake_pose_publisher',
            name='fake_pose_publisher',
            parameters=[{
                'init_x': 5.225,    # E5 페어 중점 + offset/2
                'init_y': 0.0,
                'init_yaw': 0.0,
                'base_frame': 'robot1/base_link',
                'body_color_r': 0.2,
                'body_color_g': 0.6,
                'body_color_b': 1.0,
            }],
            output='screen',
        ),
        Node(
            package='apro_waypoint_follower',
            executable='follower_node',
            name='apro_waypoint_follower',
            parameters=[
                follower_config,
                {'robot_id': 'robot1', 'base_frame': 'robot1/base_link'},
            ],
            output='screen',
        ),
        Node(
            package='apro_waypoint_follower',
            executable='apro_pair_follower',
            name='apro_pair_follower',
            parameters=[{'robot_id': 'robot1'}],
            output='screen',
        ),
    ])

    robot2_group = GroupAction([
        PushRosNamespace('robot2'),
        Node(
            package='apro_waypoint_follower',
            executable='fake_pose_publisher',
            name='fake_pose_publisher',
            parameters=[{
                'init_x': 4.775,    # E5 페어 중점 - offset/2
                'init_y': 0.0,
                'init_yaw': 0.0,
                'base_frame': 'robot2/base_link',
                'body_color_r': 1.0,
                'body_color_g': 0.3,
                'body_color_b': 0.3,
            }],
            output='screen',
        ),
        Node(
            package='apro_waypoint_follower',
            executable='follower_node',
            name='apro_waypoint_follower',
            parameters=[
                follower_config,
                {'robot_id': 'robot2', 'base_frame': 'robot2/base_link'},
            ],
            output='screen',
        ),
        Node(
            package='apro_waypoint_follower',
            executable='apro_pair_follower',
            name='apro_pair_follower',
            parameters=[{'robot_id': 'robot2'}],
            output='screen',
        ),
    ])

    return LaunchDescription([
        robot1_group,
        robot2_group,
        Node(
            package='apro_waypoint_follower',
            executable='path_publisher',
            name='path_publisher',
            output='screen',
        ),
        Node(
            package='apro_waypoint_follower',
            executable='path_visualizer',
            name='path_visualizer',
            output='screen',
        ),
        Node(
            package='rviz2',
            executable='rviz2',
            name='rviz2',
            arguments=['-d', rviz_config],
            output='screen',
        ),
    ])
