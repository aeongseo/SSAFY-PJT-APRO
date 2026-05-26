"""단일 로봇 spawn 검증용 launch — Task 2.

빈 Gazebo world를 띄우고 그 안에 apro_robot 1대를 spawn한다.

사용:
  ros2 launch apro_sim spawn_robot.launch.py
  ros2 launch apro_sim spawn_robot.launch.py robot_id:=robot1 x:=0.0 y:=0.0

검증:
  1. Gazebo 창에 로봇 모델(검은 차체 + 흰 마커 + 노란 롤러 4개 + 검은 휠 4개) 보임
  2. ▶ 플레이 후 /cmd_vel publish 로 메카넘 이동 확인:
       ros2 topic pub --rate 10 /cmd_vel geometry_msgs/msg/Twist \
         "{linear: {x: 0.2}, angular: {z: 0.0}}"
"""
import os

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import Command, LaunchConfiguration, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    pkg_apro_sim = get_package_share_directory('apro_sim')
    pkg_ros_gz_sim = get_package_share_directory('ros_gz_sim')

    xacro_path = os.path.join(pkg_apro_sim, 'urdf', 'robot.urdf.xacro')

    robot_id = LaunchConfiguration('robot_id')
    x = LaunchConfiguration('x')
    y = LaunchConfiguration('y')
    yaw = LaunchConfiguration('yaw')

    # xacro → URDF 문자열 변환
    # ParameterValue로 str 타입 명시 — 안 그러면 robot_state_publisher 가 YAML 파싱 시도해서 에러
    robot_description = ParameterValue(
        Command(['xacro ', xacro_path]),
        value_type=str,
    )

    # Gazebo Harmonic 빈 world 실행
    gz_sim = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(pkg_ros_gz_sim, 'launch', 'gz_sim.launch.py')
        ),
        launch_arguments={'gz_args': '-r empty.sdf'}.items(),
    )

    # robot_state_publisher — joint_states를 tf로 broadcasting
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

    # ros_gz_sim create — URDF를 Gazebo에 spawn
    spawn_robot = Node(
        package='ros_gz_sim',
        executable='create',
        arguments=[
            '-topic', 'robot_description',
            '-name', robot_id,
            '-x', x,
            '-y', y,
            '-Y', yaw,
        ],
        output='screen',
    )

    # ros_gz_bridge — Gazebo ↔ ROS2 토픽 변환
    # 최소 구성: /cmd_vel (ROS → GZ), /odom (GZ → ROS), /clock (GZ → ROS), /joint_states (GZ → ROS)
    bridge = Node(
        package='ros_gz_bridge',
        executable='parameter_bridge',
        name='ros_gz_bridge',
        output='screen',
        arguments=[
            '/cmd_vel@geometry_msgs/msg/Twist@gz.msgs.Twist',
            '/odom@nav_msgs/msg/Odometry@gz.msgs.Odometry',
            '/clock@rosgraph_msgs/msg/Clock@gz.msgs.Clock',
            '/joint_states@sensor_msgs/msg/JointState@gz.msgs.Model',
            '/tf@tf2_msgs/msg/TFMessage@gz.msgs.Pose_V',
        ],
        parameters=[{'use_sim_time': True}],
    )

    return LaunchDescription([
        DeclareLaunchArgument('robot_id', default_value='robot1',
                              description='Gazebo 모델 이름 (스폰 식별자)'),
        DeclareLaunchArgument('x', default_value='0.0'),
        DeclareLaunchArgument('y', default_value='0.0'),
        DeclareLaunchArgument('yaw', default_value='0.0'),
        gz_sim,
        robot_state_publisher,
        spawn_robot,
        bridge,
    ])
