#!/usr/bin/env python3
"""
정적 이미지 파일을 /image, /camera_info 토픽으로 주기 발행하는 헬퍼 노드.

WSL2 환경에서 카메라 없이 apriltag_ros 검출 파이프라인을 검증하기 위한 용도.
실제 카메라 연결 단계(RPi5 포팅)에서는 이 노드를 v4l2_camera 또는
camera_ros 노드로 대체한다.
"""

import os

import cv2
import rclpy
from cv_bridge import CvBridge
from rclpy.node import Node
from sensor_msgs.msg import CameraInfo, Image


class StaticImagePublisher(Node):
    def __init__(self):
        super().__init__('static_image_publisher')

        # 파라미터 선언
        self.declare_parameter('image_path', '')
        self.declare_parameter('frame_id', 'camera_optical_frame')
        self.declare_parameter('publish_rate_hz', 10.0)
        # 더미 카메라 내부 파라미터 (640x480 가정, 일반적인 값)
        self.declare_parameter('image_width', 640)
        self.declare_parameter('image_height', 480)
        self.declare_parameter('fx', 600.0)
        self.declare_parameter('fy', 600.0)
        # 수정 후
        self.declare_parameter('cx', -1.0)  # -1 = 자동 계산
        self.declare_parameter('cy', -1.0)

        image_path = self.get_parameter('image_path').value
        if not image_path or not os.path.isfile(image_path):
            self.get_logger().error(f'image_path가 유효하지 않음: {image_path}')
            raise FileNotFoundError(image_path)

        self.frame_id = self.get_parameter('frame_id').value
        rate = self.get_parameter('publish_rate_hz').value

        # 이미지 한 번만 읽고 메모리 보관
        self.cv_image = cv2.imread(image_path, cv2.IMREAD_COLOR)
        if self.cv_image is None:
            self.get_logger().error(f'OpenCV가 이미지를 읽지 못함: {image_path}')
            raise RuntimeError(f'failed to read {image_path}')

        h, w = self.cv_image.shape[:2]
        self.get_logger().info(f'이미지 로드: {image_path} ({w}x{h})')

        self.bridge = CvBridge()

        # CameraInfo 미리 생성 (매 발행마다 stamp만 갱신)
        self.camera_info = CameraInfo()
        self.camera_info.width = self.get_parameter('image_width').value
        self.camera_info.height = self.get_parameter('image_height').value
        fx = self.get_parameter('fx').value
        fy = self.get_parameter('fy').value
        cx_param = self.get_parameter('cx').value
        cy_param = self.get_parameter('cy').value
        cx = cx_param if cx_param > 0 else self.camera_info.width / 2.0
        cy = cy_param if cy_param > 0 else self.camera_info.height / 2.0
        self.camera_info.k = [fx, 0.0, cx, 0.0, fy, cy, 0.0, 0.0, 1.0]
        self.camera_info.d = [0.0, 0.0, 0.0, 0.0, 0.0]  # 왜곡 0 가정
        self.camera_info.r = [1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0]
        self.camera_info.p = [fx, 0.0, cx, 0.0, 0.0, fy, cy, 0.0, 0.0, 0.0, 1.0, 0.0]
        self.camera_info.distortion_model = 'plumb_bob'

        # Publisher 생성
        self.image_pub = self.create_publisher(Image, 'image', 10)
        self.info_pub = self.create_publisher(CameraInfo, 'camera_info', 10)

        # 주기 타이머
        period = 1.0 / rate
        self.timer = self.create_timer(period, self.publish_once)
        self.get_logger().info(f'{rate} Hz로 발행 시작')

    def publish_once(self):
        stamp = self.get_clock().now().to_msg()

        img_msg = self.bridge.cv2_to_imgmsg(self.cv_image, encoding='bgr8')
        img_msg.header.stamp = stamp
        img_msg.header.frame_id = self.frame_id

        self.camera_info.header.stamp = stamp
        self.camera_info.header.frame_id = self.frame_id

        self.image_pub.publish(img_msg)
        self.info_pub.publish(self.camera_info)

        # 추가: 매 발행마다 디버그 로그 (Throttle 없이)
        self.get_logger().debug('published image+info')


def main(args=None):
    rclpy.init(args=args)
    node = StaticImagePublisher()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()