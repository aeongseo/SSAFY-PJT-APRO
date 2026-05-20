"""풀맵 + 페어 1쌍 — robot/src 의 실로봇 컨트롤러 그대로 사용.

설계 (메모리 feedback_sim_uses_robot_code):
  시뮬 = 실로봇 코드 검증 환경. sim 은 Gazebo/물리/측위 ground truth 만 담당, 제어는
  develop 의 apro_waypoint_follower + apro_pair_follower + apro_mqtt_bridge 그대로.

구성:
  - robot1 (leader)   : apro_waypoint_follower → pure pursuit + reverse 처리
  - robot2 (follower) : apro_waypoint_follower (PairRole 후 idle) + apro_pair_follower
  - apro_mqtt_bridge  : VDA5050 order → OrderQueue → /follower/path / /lift_cmd 순차
  - apro_sim 측 보조 : gz_pose_to_amcl, kinematic_attach, gripper_control, pair_role_publisher

PairRole 은 시뮬 시작 시 자동 발행 (auto_publish_on_start=true) → 페어 즉시 활성.
"""
import math
import os
import random

from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import (
    AppendEnvironmentVariable,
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
        # "Moved backwards in time" 워닝 폭주 억제 (sim time jitter 무해함)
        arguments=['--ros-args', '--log-level', 'robot_state_publisher:=ERROR'],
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


def _waypoint_follower(robot_id):
    """robot/src/apro_waypoint_follower/follower_node.py 그대로 사용.

    namespace 안에서 cmd_vel/amcl_pose 자동 매핑.
    /follower/path, /follower/status 는 follower_node 가 절대 토픽으로 pub/sub —
    시뮬은 robot1/robot2 분리 필요해서 발행 측도 namespace 토픽으로 remap.
    (실로봇은 머신당 1 follower 라 absolute 토픽 그대로 OK)
    """
    return Node(
        package='apro_waypoint_follower', executable='follower_node',
        name='apro_waypoint_follower', namespace=robot_id, output='screen',
        parameters=[{
            'robot_id': robot_id,
            'lookahead_distance': 0.4,
            'target_linear_velocity': 0.2,
            'max_angular_velocity': 1.0,
            'goal_tolerance': 0.05,
            'waypoint_tolerance': 0.15,
            # 무한 발산 stop 용 (0.5m 넘어가면 STOPPED_DEVIATION 으로 페어 정지)
            'cross_track_error_threshold': 0.5,
            'control_frequency': 20.0,
            'map_frame': 'map',
            # URDF→SDF 변환 시 base_link 가 base_footprint 에 흡수됨 (Task 3 함정)
            'base_frame': 'base_footprint',
            'pair_axis_distance': 0.225,
            'rotation_omega': 0.5,
            'rotation_yaw_tolerance': 0.035,
            'use_sim_time': True,
        }],
        remappings=[
            ('/follower/path',   f'/{robot_id}/follower/path'),
            ('/follower/status', f'/{robot_id}/follower/status'),
        ],
    )


def _pair_follower(robot_id):
    return Node(
        package='apro_waypoint_follower', executable='apro_pair_follower',
        name='apro_pair_follower', namespace=robot_id, output='screen',
        parameters=[{
            'robot_id': robot_id,
            'pair_follower_offset': 0.45,   # leader-follower 거리 (2 × pair_axis_distance)
            'k_linear': 1.5,
            'k_angular': 1.5,
            'max_linear_velocity': 0.5,
            'max_angular_velocity': 1.5,
            'control_frequency': 20.0,
            'use_sim_time': True,
        }],
    )


def generate_launch_description():
    pkg_apro_sim = get_package_share_directory('apro_sim')
    pkg_ros_gz_sim = get_package_share_directory('ros_gz_sim')

    world_path = os.path.join(pkg_apro_sim, 'worlds', 'parking_full.sdf')
    car_path = os.path.join(pkg_apro_sim, 'worlds', 'car.sdf')   # entry slot — Ioniq 5
    worlds_dir = os.path.join(pkg_apro_sim, 'worlds')
    xacro_path = os.path.join(pkg_apro_sim, 'urdf', 'robot.urdf.xacro')
    bridge_config = os.path.join(pkg_apro_sim, 'config', 'bridge_pair.yaml')

    leader_x, leader_y = 0.225, 0.0
    follower_x, follower_y = -0.225, 0.0
    # 페어 분리축 = X (standby 슬롯 장축과 평행, 주차 슬롯 Y 와 수직).
    # leader=+X end, follower=-X end.
    # spawn yaw=0 (facing +X) → 첫 segment standby→aisle1_r (-X) reverse 모션 자연스러움.
    # 차량 픽업 시 leader 가 차량 앞부분(+X = 앞바퀴 옆), follower 가 뒷바퀴 옆.
    yaw = 0.0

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

    # 사전 주차 차량은 car_spawner 노드가 BE 조회 후 동적 spawn (parked records 기반).
    # kinematic_attach 는 /cars/registry 토픽으로 차량 목록 받음.
    # 사전 주차 — apriltag 14/29/47 (= P1-5, P3-2, P4-6) 제외, 나머지 25 슬롯 Ioniq 5
    _all_parked_tags = [
        # P1: [10,11,12,13,14,15,1] → skip 14
        10, 11, 12, 13, 15, 1,
        # P2: [22,23,24,25,26,27,7]
        22, 23, 24, 25, 26, 27, 7,
        # P3: [28,29,30,31,32,33,34] → skip 29
        28, 30, 31, 32, 33, 34,
        # P4: [42,43,44,45,46,47,48] → skip 47
        42, 43, 44, 45, 46, 48,
    ]
    car_spawner = Node(
        package='apro_sim', executable='car_spawner', name='car_spawner',
        output='screen',
        parameters=[{
            'world_name': 'parking',
            'sdf_dir': worlds_dir,
            'startup_delay_sec': 10.0,
            'allowed_apriltag_ids': _all_parked_tags,
            'ioniq_apriltag_ids': _all_parked_tags,
            'tesla_apriltag_ids': [-1],
            'use_sim_time': True,
        }],
    )

    rsp1 = _rsp('robot1', robot1_description)
    rsp2 = _rsp('robot2', robot2_description)

    spawn_robot1 = _spawn_robot('robot1', leader_x, leader_y, yaw)
    spawn_robot2 = _spawn_robot('robot2', follower_x, follower_y, yaw)

    pose_bridge1 = _pose_bridge('robot1')
    pose_bridge2 = _pose_bridge('robot2')

    # 실로봇 컨트롤러 — robot/src 그대로
    wf1 = _waypoint_follower('robot1')
    wf2 = _waypoint_follower('robot2')
    pf2 = _pair_follower('robot2')

    # PairRole 자동 발행 — 시뮬 시작 시 페어 즉시 활성화
    pair_role = Node(
        package='apro_sim', executable='pair_role_publisher',
        name='pair_role_publisher', output='screen',
        parameters=[{
            'pair_id': 'pair1',
            'leader_id': 'robot1',
            'follower_id': 'robot2',
            'topic': '/pair/role',
            'lift_cmd_topic': '/lift_cmd',
            'auto_publish_on_start': True,
            'use_sim_time': True,
        }],
    )

    # MQTT bridge — 실로봇과 동일 architecture (머신당 1 mqtt_client_node, 두 머신 = 2 instance).
    # 시뮬은 한 PC 에 두 로봇 → namespace 로 분리 + state_aggregator 의 절대 토픽 remap.
    # 그래야 각자 자기 odom/status 받아 state.agvPosition 정상 발행.
    mqtt_broker = LaunchConfiguration('mqtt_broker')
    mqtt_port = LaunchConfiguration('mqtt_port')

    def _mqtt_bridge(robot_id):
        return Node(
            package='apro_mqtt_bridge', executable='mqtt_client_node',
            name='mqtt_client_node', namespace=robot_id, output='screen',
            parameters=[{
                'broker_host': mqtt_broker,
                'broker_port': ParameterValue(mqtt_port, value_type=int),
                'keepalive_sec': 30,
                'robot_code': robot_id,
                'state_publish_hz': 1.0,
                'default_map_id': 'parking',
                'use_sim_time': True,
            }],
            # state_aggregator 가 절대 토픽 (/odom 등) 구독 — 실로봇은 머신마다 자기 토픽이라
            # 문제 없지만 시뮬은 namespace 라 매핑 필요.
            remappings=[
                ('/odom',            f'/{robot_id}/odom'),
                ('/follower/path',   f'/{robot_id}/follower/path'),
                ('/follower/status', f'/{robot_id}/follower/status'),
                ('/wheel_omega',     f'/{robot_id}/wheel_omega'),
                ('/robot_status',    f'/{robot_id}/robot_status'),
            ],
        )

    mqtt_bridge_1 = _mqtt_bridge('robot1')   # leader — BE 가 order 발행
    mqtt_bridge_2 = _mqtt_bridge('robot2')   # follower — state 만 발행 (order 안 받음)

    # sim 측 보조 — Gazebo 통합, 차량 attach, 그리퍼 제어
    gripper_control = Node(
        package='apro_sim', executable='gripper_control_node',
        name='gripper_control_node', output='screen',
        parameters=[{
            'robots': ['robot1', 'robot2'],
            'lift_cmd_topic': '/lift_cmd',
            'open_position': 0.0,
            'close_position': 1.5707963,
            'use_sim_time': True,
        }],
    )

    attach_node = Node(
        package='apro_sim', executable='kinematic_attach_node',
        name='kinematic_attach_node', output='screen',
        parameters=[{
            'world_name': 'parking',
            # entry car ('car') 만 초기 등록. 사전 주차 차량은 /cars/registry 로 동적 수신.
            'car_names': ['car'],
            'car_positions_x': [car_x],
            'car_positions_y': [car_y],
            'attach_max_distance': 0.5,
            'z_offset': 0.20,
            'update_rate': 20.0,
            'leader_pose_topic': '/robot1/amcl_pose',
            'follower_pose_topic': '/robot2/amcl_pose',
            'lift_cmd_topic': '/lift_cmd',
            'use_sim_time': True,
        }],
    )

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
        # Gazebo 가 mesh URI (apro_sim/meshes/...) 를 share 경로에서 찾도록.
        # package:// 는 ROS 스킴이라 Gazebo 가 못 풀음 — share/ 를 resource path 에 추가.
        AppendEnvironmentVariable(
            name='GZ_SIM_RESOURCE_PATH',
            value=os.path.dirname(pkg_apro_sim),
        ),
        gz_sim,
        bridge,
        rsp1, rsp2,
        TimerAction(period=5.0, actions=[spawn_car]),
        TimerAction(period=6.0, actions=[spawn_robot2]),
        TimerAction(period=8.0, actions=[spawn_robot1]),
        # 측위 + 컨트롤러 + 보조 노드들 (spawn 안정 후)
        TimerAction(period=11.0, actions=[
            pose_bridge1, pose_bridge2,
            wf1, wf2, pf2,
            pair_role,
            gripper_control,
            attach_node,
            car_spawner,
        ]),
        # MQTT bridge — 다른 노드 다 뜬 후 (broker 안 떠있어도 시뮬 작동 보존). 2 인스턴스.
        TimerAction(period=14.0, actions=[mqtt_bridge_1, mqtt_bridge_2]),
    ])
