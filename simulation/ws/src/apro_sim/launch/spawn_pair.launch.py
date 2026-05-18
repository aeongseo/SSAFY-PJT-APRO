"""풀맵 + 페어 1쌍 — 3-mode pair midpoint 컨트롤러 (Task 5 final).

페어는 항상 결합. 3 모드 (FORWARD/REVERSE/ROTATE), pair_center 기준.
develop 의 apro_waypoint_follower 는 시뮬에서 미사용 (pure pursuit 가 3-mode 위반).
sim_pair_controller 가 이상적 알고리즘 (현대위아 컨셉) 을 구현.
"""
import math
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


PI_HALF = math.pi / 2


def _make_robot_description(xacro_path, robot_id):
    args = [
        'xacro ', xacro_path,
        ' drive_mode:=velocity',
        f' cmd_vel_topic:=/{robot_id}/cmd_vel',
        f' odom_topic:=/{robot_id}/odom',
        f' joint_states_topic:=/{robot_id}/joint_states',
        f' tf_topic:=/{robot_id}/tf',
        f' odom_frame:={robot_id}/odom',
        ' base_frame:=base_footprint',
        # 그리퍼 토픽 (좌/우 2개)
        f' left_gripper_topic:=/{robot_id}/left_gripper_cmd',
        f' right_gripper_topic:=/{robot_id}/right_gripper_cmd',
    ]
    return ParameterValue(Command(args), value_type=str)


def _spawn_robot(robot_id, x, y, yaw):
    return Node(
        package='ros_gz_sim', executable='create',
        name=f'spawn_{robot_id}',
        arguments=[
            '-topic', f'/{robot_id}/robot_description',
            '-name', robot_id,
            '-x', str(x), '-y', str(y), '-Y', str(yaw),
        ],
        output='screen',
    )


def _rsp(robot_id, robot_description):
    return Node(
        package='robot_state_publisher', executable='robot_state_publisher',
        name='robot_state_publisher', namespace=robot_id, output='screen',
        parameters=[{
            'robot_description': robot_description,
            'use_sim_time': True,
        }],
    )


def _pose_bridge(robot_id):
    return Node(
        package='apro_sim', executable='gz_pose_to_amcl',
        name='gz_pose_to_amcl', namespace=robot_id, output='screen',
        parameters=[{
            'robot_id': robot_id,
            'output_frame': 'map',
            'input_topic': 'odom',
            'output_topic': 'amcl_pose',
            'use_sim_time': True,
        }],
    )


def generate_launch_description():
    pkg_apro_sim = get_package_share_directory('apro_sim')
    pkg_ros_gz_sim = get_package_share_directory('ros_gz_sim')

    world_path = os.path.join(pkg_apro_sim, 'worlds', 'parking_full.sdf')
    car_path = os.path.join(pkg_apro_sim, 'worlds', 'car.sdf')
    xacro_path = os.path.join(pkg_apro_sim, 'urdf', 'robot.urdf.xacro')
    bridge_config = os.path.join(pkg_apro_sim, 'config', 'bridge_pair.yaml')

    leader_x, leader_y = 0.0, 0.225
    follower_x, follower_y = 0.0, -0.225
    yaw = PI_HALF

    car_x, car_y = 0.0, 0.875

    robot1_description = _make_robot_description(xacro_path, 'robot1')
    robot2_description = _make_robot_description(xacro_path, 'robot2')

    gz_sim = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(pkg_ros_gz_sim, 'launch', 'gz_sim.launch.py')
        ),
        launch_arguments={'gz_args': f'-r {world_path}'}.items(),
    )

    bridge = Node(
        package='ros_gz_bridge', executable='parameter_bridge',
        name='ros_gz_bridge', output='screen',
        parameters=[
            {'config_file': bridge_config},
            {'use_sim_time': True},
        ],
    )

    spawn_car = Node(
        package='ros_gz_sim', executable='create', name='spawn_car',
        arguments=[
            '-file', car_path, '-name', 'car',
            '-x', str(car_x), '-y', str(car_y), '-z', '0.20',
        ],
        output='screen',
    )

    rsp1 = _rsp('robot1', robot1_description)
    rsp2 = _rsp('robot2', robot2_description)

    spawn_robot1 = _spawn_robot('robot1', leader_x, leader_y, yaw)
    spawn_robot2 = _spawn_robot('robot2', follower_x, follower_y, yaw)

    pair_controller = Node(
        package='apro_sim', executable='sim_pair_controller',
        name='sim_pair_controller', output='screen',
        parameters=[{
            'linear_velocity': 0.2,
            'angular_velocity': 0.5,
            'position_tolerance': 0.05,  # 5cm — 코너에서 정확히 멈추도록
            'yaw_tolerance': 0.05,
            'pair_axis_distance': 0.225,
            'control_frequency': 20.0,
            'leader_pose_topic': '/robot1/amcl_pose',
            'follower_pose_topic': '/robot2/amcl_pose',
            'leader_cmd_topic': '/robot1/cmd_vel',
            'follower_cmd_topic': '/robot2/cmd_vel',
            # MQTT bridge 가 /follower/path 로 발행 → 같은 토픽 구독
            # 수동 test_path_publisher 도 target_topic=/follower/path 로 호환
            'path_topic': '/follower/path',
            'status_topic': '/pair/status',
            'use_sim_time': True,
        }],
    )

    # MQTT bridge — VDA5050 order → /follower/path / /lift_cmd Bool
    # 기본: EC2 broker (Lightsail SG 우회로 8083→1883 매핑). launch arg override 가능:
    #   ros2 launch apro_sim spawn_pair.launch.py mqtt_broker:=localhost mqtt_port:=1883
    mqtt_broker = LaunchConfiguration('mqtt_broker')
    mqtt_port = LaunchConfiguration('mqtt_port')
    mqtt_bridge = Node(
        package='apro_mqtt_bridge', executable='mqtt_client_node',
        name='mqtt_client_node', output='screen',
        parameters=[{
            'broker_host': mqtt_broker,
            'broker_port': ParameterValue(mqtt_port, value_type=int),
            'keepalive_sec': 30,
            'robot_code': 'robot1',   # 페어 대표 (leader)
            'state_publish_hz': 1.0,
            'default_map_id': 'parking',
            'use_sim_time': True,
        }],
    )

    gripper_control = Node(
        package='apro_sim', executable='gripper_control_node',
        name='gripper_control_node', output='screen',
        parameters=[{
            'robots': ['robot1', 'robot2'],
            'lift_cmd_topic': '/lift_cmd',
            'open_position': 0.0,
            'close_position': 1.5707963,  # 90도 swing-out (revolute)
            'use_sim_time': True,
        }],
    )

    attach_node = Node(
        package='apro_sim', executable='kinematic_attach_node',
        name='kinematic_attach_node', output='screen',
        parameters=[{
            'world_name': 'parking',
            'car_name': 'car',
            'z_offset': 0.20,
            'update_rate': 20.0,
            'leader_pose_topic': '/robot1/amcl_pose',
            'follower_pose_topic': '/robot2/amcl_pose',
            'lift_cmd_topic': '/lift_cmd',
            'use_sim_time': True,
        }],
    )

    pose_bridge1 = _pose_bridge('robot1')
    pose_bridge2 = _pose_bridge('robot2')

    return LaunchDescription([
        DeclareLaunchArgument('use_sim_time', default_value='true'),
        DeclareLaunchArgument(
            'mqtt_broker', default_value='k14a109.p.ssafy.io',
            description='MQTT broker host. 실로봇과 동일하게 EC2 broker 기본.',
        ),
        DeclareLaunchArgument(
            'mqtt_port', default_value='8083',
            description='MQTT broker port. EC2 Lightsail SG 우회로 8083→1883 매핑.',
        ),
        gz_sim,
        bridge,
        rsp1, rsp2,
        TimerAction(period=5.0, actions=[spawn_car]),
        TimerAction(period=6.0, actions=[spawn_robot2]),
        TimerAction(period=8.0, actions=[spawn_robot1]),
        TimerAction(period=11.0, actions=[
            pose_bridge1, pose_bridge2,
            pair_controller,
            gripper_control,
            attach_node,
        ]),
        # MQTT bridge — 시뮬 노드 다 뜬 후 (broker 안 떠있어도 시뮬 작동 보존)
        TimerAction(period=14.0, actions=[mqtt_bridge]),
    ])
