"""주차장 world + 차량 + 로봇 + apro_waypoint_follower + amcl 브릿지 — Task 4.

Task 3 의 spawn_world.launch.py 위에 다음을 추가:
  - drive_mode=velocity (VelocityControl plugin, 사선 동작)
  - gz_pose_to_amcl 노드 (Gazebo /odom → /amcl_pose)
  - apro_waypoint_follower 노드 (기존 robot/src/, 심볼릭 링크로 빌드)

흐름:
  외부 publisher (test_path_publisher 또는 mqtt_bridge) → /follower/path
    → apro_waypoint_follower 가 amcl_pose 받아 pure pursuit
    → /cmd_vel 발행
    → Gazebo VelocityControl plugin 이 body 에 직접 속도 적용
    → robot 움직임
    → OdometryPublisher → /odom
    → gz_pose_to_amcl → /amcl_pose (피드백 루프 닫힘)

검증:
  ros2 launch apro_sim spawn_world_with_follower.launch.py
  # 다른 터미널:
  ros2 run apro_sim test_path_publisher --ros-args -p shape:=square
  ros2 run apro_sim test_path_publisher --ros-args -p shape:=diagonal
"""
import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import (
    DeclareLaunchArgument,
    IncludeLaunchDescription,
    TimerAction,
)
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import Command, LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description():
    pkg_apro_sim = get_package_share_directory('apro_sim')
    pkg_ros_gz_sim = get_package_share_directory('ros_gz_sim')

    world_path = os.path.join(pkg_apro_sim, 'worlds', 'parking.sdf')
    car_path = os.path.join(pkg_apro_sim, 'worlds', 'car.sdf')
    xacro_path = os.path.join(pkg_apro_sim, 'urdf', 'robot.urdf.xacro')
    params_path = os.path.join(pkg_apro_sim, 'config', 'follower_params.yaml')

    robot_x = LaunchConfiguration('robot_x')
    robot_y = LaunchConfiguration('robot_y')
    robot_yaw = LaunchConfiguration('robot_yaw')
    enable_car = LaunchConfiguration('enable_car')

    # drive_mode=velocity 로 메카넘 사선 해결, enable_attach=true 로 차량 결합
    # base_frame 은 base_footprint (URDF→SDF 변환에서 base_link 가 흡수됨)
    robot_description = ParameterValue(
        Command([
            'xacro ', xacro_path,
            ' enable_attach:=true',
            ' attach_topic:=/robot1/detach',
            ' attach_car_model:=car',
            ' drive_mode:=velocity',
        ]),
        value_type=str,
    )

    gz_sim = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(pkg_ros_gz_sim, 'launch', 'gz_sim.launch.py')
        ),
        launch_arguments={'gz_args': f'-r {world_path}'}.items(),
    )

    spawn_car = Node(
        package='ros_gz_sim',
        executable='create',
        arguments=[
            '-file', car_path,
            '-name', 'car',
            '-x', robot_x,
            '-y', robot_y,
            '-z', '0.18',
        ],
        output='screen',
        condition=__import__('launch.conditions', fromlist=['IfCondition']).IfCondition(enable_car),
    )

    robot_state_publisher = Node(
        package='robot_state_publisher',
        executable='robot_state_publisher',
        name='robot_state_publisher',
        output='screen',
        parameters=[{
            'robot_description': robot_description,
            'use_sim_time': True,
        }],
    )

    spawn_robot = Node(
        package='ros_gz_sim',
        executable='create',
        arguments=[
            '-topic', 'robot_description',
            '-name', 'robot1',
            '-x', robot_x,
            '-y', robot_y,
            '-Y', robot_yaw,
        ],
        output='screen',
    )

    detach_node = Node(
        package='apro_sim',
        executable='detach_node',
        name='detach_node',
        output='screen',
        parameters=[{'robot_id': 'robot1'}],
        remappings=[
            ('lift_cmd', '/lift_cmd'),
            ('detach', '/robot1/detach'),
        ],
    )

    # Gazebo /odom → /amcl_pose 변환
    # follower 의 map_frame 파라미터가 'map' 이므로 output_frame 도 'map'
    gz_pose_to_amcl = Node(
        package='apro_sim',
        executable='gz_pose_to_amcl',
        name='gz_pose_to_amcl',
        output='screen',
        parameters=[{
            'robot_id': 'robot1',
            'output_frame': 'map',
            'input_topic': 'odom',
            'output_topic': 'amcl_pose',
        }],
    )

    # apro_waypoint_follower — robot/src/ 의 심볼릭 링크로 빌드된 동일 코드
    # base_frame 은 base_footprint (URDF→SDF 변환에서 base_link 흡수됨)
    waypoint_follower = Node(
        package='apro_waypoint_follower',
        executable='follower_node',
        name='apro_waypoint_follower',
        output='screen',
        parameters=[
            params_path,
            {'use_sim_time': True, 'base_frame': 'base_footprint'},
        ],
    )

    # Bridge YAML 설정 — Gazebo Harmonic 의 /world/parking/clock 을 ROS /clock 으로 매핑.
    # CLI 인자 형식 (topic@ros_type@gz_type) 은 양쪽 토픽명이 같아야 해서 clock 처리 불가.
    bridge_config = os.path.join(pkg_apro_sim, 'config', 'bridge.yaml')
    bridge = Node(
        package='ros_gz_bridge',
        executable='parameter_bridge',
        name='ros_gz_bridge',
        output='screen',
        parameters=[
            {'config_file': bridge_config},
            {'use_sim_time': True},
        ],
    )

    return LaunchDescription([
        DeclareLaunchArgument('robot_x', default_value='-1.5'),
        DeclareLaunchArgument('robot_y', default_value='1.0'),
        DeclareLaunchArgument('robot_yaw', default_value='0.0'),
        DeclareLaunchArgument(
            'enable_car', default_value='true',
            description='차량 spawn + DetachableJoint 활성화 여부 (false 면 단독 로봇만)',
        ),
        gz_sim,
        robot_state_publisher,
        bridge,
        spawn_car,
        TimerAction(period=2.0, actions=[spawn_robot]),
        TimerAction(period=4.0, actions=[
            detach_node,
            gz_pose_to_amcl,
            waypoint_follower,
        ]),
    ])
