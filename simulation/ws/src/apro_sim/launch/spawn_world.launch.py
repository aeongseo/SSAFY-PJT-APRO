"""주차장 world + 차량 + 로봇 1대 + detach 노드 launch — Task 3.

순서:
  1. parking.sdf world 시작 (슬롯 4개, AprilTag 마커)
  2. car 모델 spawn (슬롯 s3 위치, robot 위에 살짝 띄움)
  3. robot 모델 spawn (slot s3 위치) — enable_attach=true, DetachableJoint plugin이
     시작 시 car와 fixed joint로 결합
  4. detach_node 실행 — lift_cmd("detach") 받으면 결합 해제
  5. ros_gz_bridge — cmd_vel/odom/clock/joint_states/tf + detach 토픽

시연 흐름:
  ros2 launch apro_sim spawn_world.launch.py
  # → 로봇이 차량을 든 상태로 slot s3에 spawn

  # 다른 슬롯으로 운반
  ros2 topic pub --once /cmd_vel geometry_msgs/msg/Twist "{linear: {x: 0.3}}"
  ros2 topic pub --once /cmd_vel geometry_msgs/msg/Twist "{linear: {x: 0.0}}"

  # 차량 detach
  ros2 topic pub --once /lift_cmd std_msgs/msg/String "{data: 'detach'}"
  # → 차량은 그 위치에 남고, 로봇만 자유 이동 가능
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

    # 로봇 + 차량 시작 위치 (슬롯 s3: x=-1.5, y=1.0)
    robot_x = LaunchConfiguration('robot_x')
    robot_y = LaunchConfiguration('robot_y')
    robot_yaw = LaunchConfiguration('robot_yaw')

    # xacro: enable_attach=true 로 DetachableJoint plugin 활성화
    robot_description = ParameterValue(
        Command([
            'xacro ', xacro_path,
            ' enable_attach:=true',
            ' attach_topic:=/robot1/detach',
            ' attach_car_model:=car',
        ]),
        value_type=str,
    )

    # Gazebo + parking world
    gz_sim = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(pkg_ros_gz_sim, 'launch', 'gz_sim.launch.py')
        ),
        launch_arguments={'gz_args': f'-r {world_path}'}.items(),
    )

    # 차량 spawn — robot 보다 살짝 위 (z=0.18, 로봇 차체 윗면 위)
    # robot.base_link z = wheel_radius = 0.08, body 윗면 = 0.08 + 0.025 = 0.105
    # car.car_link 의 model pose z = 0.10 (model SDF). 추가 z 오프셋 +0.08 정도면 차체 위에 살짝.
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
    )

    # robot_state_publisher (URDF → tf)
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

    # 로봇 spawn — 차량이 spawn 된 후 2초 뒤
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

    # detach_node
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

    # ros_gz_bridge — Gazebo ↔ ROS2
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
            # Detach trigger: ROS Empty → gz Empty
            '/robot1/detach@std_msgs/msg/Empty@gz.msgs.Empty',
        ],
        parameters=[{'use_sim_time': True}],
    )

    return LaunchDescription([
        DeclareLaunchArgument('robot_x', default_value='-1.5'),
        DeclareLaunchArgument('robot_y', default_value='1.0'),
        DeclareLaunchArgument('robot_yaw', default_value='0.0'),
        gz_sim,
        robot_state_publisher,
        bridge,
        spawn_car,
        # 차량이 먼저 spawn 되고 2초 뒤 로봇 spawn — DetachableJoint plugin이 car 모델을 찾을 수 있도록
        TimerAction(period=2.0, actions=[spawn_robot]),
        # detach_node는 bridge 가 떠야 publish 가능 → 4초 후 시작
        TimerAction(period=4.0, actions=[detach_node]),
    ])
