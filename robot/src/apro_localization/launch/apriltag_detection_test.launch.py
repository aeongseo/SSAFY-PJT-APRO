"""
AprilTag 검출 파이프라인 검증용 launch 파일.

구성:
  - image_publisher: 정적 이미지를 /image, /camera_info로 발행
  - apriltag_node: /image_rect, /camera_info를 구독하여 검출 → tf broadcast

WSL2 환경에서 카메라 없이 검출 흐름을 검증하기 위한 용도.
실제 카메라 연결 단계(RPi5 포팅)에서는 image_publisher를 v4l2_camera 등으로 교체,
image_proc를 추가하여 실제 rectify 수행.

사용 예시:
  # 단일 마커 이미지 (default)
  ros2 launch apro_localization apriltag_detection_test.launch.py

  # 더블 마커 이미지 (800x480)
  ros2 launch apro_localization apriltag_detection_test.launch.py \\
      image_path:=/home/seonil/ros2_jazzy_ws/apriltag_assets/test_scene_double.png \\
      image_width:=800 \\
      image_height:=480
"""

import os

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def generate_launch_description():
    # ====================================================================
    # Launch arguments (커맨드라인에서 오버라이드 가능)
    # ====================================================================
    image_path_arg = DeclareLaunchArgument(
        'image_path',
        default_value=os.path.expanduser(
            '~/ros2_jazzy_ws/apriltag_assets/test_scene_single.png'
        ),
        description='AprilTag가 포함된 정적 이미지 파일 경로',
    )

    image_width_arg = DeclareLaunchArgument(
        'image_width',
        default_value='640',
        description='이미지 너비 (px). image_path와 일치해야 함',
    )

    image_height_arg = DeclareLaunchArgument(
        'image_height',
        default_value='480',
        description='이미지 높이 (px). image_path와 일치해야 함',
    )

    publish_rate_arg = DeclareLaunchArgument(
        'publish_rate_hz',
        default_value='5.0',
        description='이미지 발행 주기 (Hz)',
    )

    tag_size_arg = DeclareLaunchArgument(
        'tag_size',
        default_value='0.1',
        description='AprilTag 물리 크기 (m). 검증 단계에서는 의미 없는 값',
    )

    fx_arg = DeclareLaunchArgument(
        'fx',
        default_value='600.0',
        description='카메라 focal length x (px). 검증 단계 더미값',
    )

    fy_arg = DeclareLaunchArgument(
        'fy',
        default_value='600.0',
        description='카메라 focal length y (px). 검증 단계 더미값',
    )

    # ====================================================================
    # Nodes
    # ====================================================================

    # 1) image_publisher: 정적 이미지를 토픽으로 발행
    #    /image → /image_rect로 remap하여 apriltag_node에 직접 연결
    #    cx, cy는 명시하지 않아 image_publisher.py의 자동 계산 (image_width/2, image_height/2) 사용
    image_publisher_node = Node(
        package='apro_localization',
        executable='image_publisher',
        name='static_image_publisher',
        output='screen',
        parameters=[{
            'image_path': LaunchConfiguration('image_path'),
            'publish_rate_hz': ParameterValue(
                LaunchConfiguration('publish_rate_hz'), value_type=float
            ),
            'frame_id': 'camera_optical_frame',
            'image_width': ParameterValue(
                LaunchConfiguration('image_width'), value_type=int
            ),
            'image_height': ParameterValue(
                LaunchConfiguration('image_height'), value_type=int
            ),
            'fx': ParameterValue(
                LaunchConfiguration('fx'), value_type=float
            ),
            'fy': ParameterValue(
                LaunchConfiguration('fy'), value_type=float
            ),
            # cx, cy는 명시하지 않음 → image_publisher.py가 자동 계산
            #   (declare_parameter('cx', -1.0) → -1이면 width/2 자동 적용)
        }],
        remappings=[
            ('image', 'image_rect'),  # apriltag_node가 image_rect를 구독
        ],
    )

    # 2) apriltag_node: 검출 → /detections 토픽 + tf broadcast
    apriltag_node = Node(
        package='apriltag_ros',
        executable='apriltag_node',
        name='apriltag_node',
        output='screen',
        parameters=[{
            'family': '36h11',
            'size': ParameterValue(
                LaunchConfiguration('tag_size'), value_type=float
            ),
        }],
    )

    return LaunchDescription([
        image_path_arg,
        image_width_arg,
        image_height_arg,
        publish_rate_arg,
        tag_size_arg,
        fx_arg,
        fy_arg,
        image_publisher_node,
        apriltag_node,
    ])