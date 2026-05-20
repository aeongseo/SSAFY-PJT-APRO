"""APRO 시연 전용 — 키보드 페어 텔레옵 (COMBO/FOLLOWER) + 자동 시퀀스.

S14P31A109-302 시연 노드. LiDAR/AMCL 없이 wheel_odom 만으로 동작.
develop 머지 금지 — 시연 전용 브랜치 (feat/ROBOT-S14P31A109-64-경로이동).

동작:
  COMBO 모드 (기본)
    w/s: 둘 다 전진/후진 (linear.x)
    a/d: 둘 다 좌/우 횡이동 (linear.y)
    q/e: 페어 중심 좌/우 회전 — 운동학 보정 적용
         vy_leader   = -wz*D/2,  vy_follower = +wz*D/2,  angular.z = wz
    z/c: 속도 scale -10% / +10% (0.1 ~ 2.0 clamp)
    1/2: 양쪽 동시 lift / lower
    space: 즉시 정지
    Enter: demo_sequence.yaml 자동 실행
    m: FOLLOWER 모드로 토글

  FOLLOWER 모드 (미세 정렬용, leader 멈춤)
    i/k: follower 전진/후진
    j/l: follower 좌/우 횡이동
    u/o: follower 자체 회전 좌/우
    space: 즉시 정지
    m: COMBO 모드 복귀
    (속도는 follower_align_scale 만큼 자동 감속)

발행 토픽 (네임스페이스 파라미터로 변경 가능):
  /leader/cmd_vel, /leader/lift_cmd
  /follower/cmd_vel, /follower/lift_cmd

구독 토픽:
  /leader/odom — 시퀀스 거리/각도 측정용 (wheel_odom_node 양쪽 RPi5 가동 필요)

안전:
  - 모든 종료 경로에서 zero Twist 한 번 발행
  - can_bridge_node 의 200ms cmd_timeout 으로 stale 명령 자동 차단
  - 시퀀스 중 Space 로 즉시 abort 가능
"""
import math
import os
import select
import sys
import termios
import tty

import rclpy
import yaml
from ament_index_python.packages import get_package_share_directory
from geometry_msgs.msg import Twist
from nav_msgs.msg import Odometry
from rclpy.node import Node
from std_msgs.msg import Bool


def yaw_from_quat(q):
    siny_cosp = 2.0 * (q.w * q.z + q.x * q.y)
    cosy_cosp = 1.0 - 2.0 * (q.y * q.y + q.z * q.z)
    return math.atan2(siny_cosp, cosy_cosp)


class KeyboardPairDemoNode(Node):

    def __init__(self, tty_settings):
        super().__init__('keyboard_pair_demo_node')

        self.declare_parameter('pair_axis_distance', 0.45)
        self.declare_parameter('max_linear_speed', 0.3)
        self.declare_parameter('max_angular_speed', 0.6)
        self.declare_parameter('speed_step', 0.1)
        self.declare_parameter('publish_hz', 20.0)
        self.declare_parameter('sequence_pause_s', 0.5)
        self.declare_parameter('sequence_timeout_factor', 1.5)
        self.declare_parameter('lift_settle_s', 0.6)
        self.declare_parameter('follower_align_scale', 0.5)
        # follower 단독 보정 — HW 캘리브레이션 차이 보상 (vx, vy 만; wz 는 페어 yaw 동기화 위해 양쪽 동일).
        self.declare_parameter('follower_vx_scale', 1.0)
        self.declare_parameter('follower_vy_scale', 1.0)
        self.declare_parameter('follower_scale_step', 0.05)
        self.declare_parameter('leader_ns', '/leader')
        self.declare_parameter('follower_ns', '/follower')
        self.declare_parameter('sequence_file', '')

        gp = self.get_parameter
        self.D = float(gp('pair_axis_distance').value)
        self.v_max = float(gp('max_linear_speed').value)
        self.w_max = float(gp('max_angular_speed').value)
        self.speed_step = float(gp('speed_step').value)
        self.publish_hz = float(gp('publish_hz').value)
        self.pause_s = float(gp('sequence_pause_s').value)
        self.timeout_factor = float(gp('sequence_timeout_factor').value)
        self.lift_settle_s = float(gp('lift_settle_s').value)
        self.follower_align_scale = float(gp('follower_align_scale').value)
        self.follower_vx_scale = float(gp('follower_vx_scale').value)
        self.follower_vy_scale = float(gp('follower_vy_scale').value)
        self.follower_scale_step = float(gp('follower_scale_step').value)
        leader_ns = gp('leader_ns').value
        follower_ns = gp('follower_ns').value
        seq_file = gp('sequence_file').value

        self.scale = 1.0
        self.mode = 'COMBO'
        self.tty_settings = tty_settings

        self.pub_leader_cmd = self.create_publisher(Twist, f'{leader_ns}/cmd_vel', 10)
        self.pub_follower_cmd = self.create_publisher(Twist, f'{follower_ns}/cmd_vel', 10)
        self.pub_leader_lift = self.create_publisher(Bool, f'{leader_ns}/lift_cmd', 10)
        self.pub_follower_lift = self.create_publisher(Bool, f'{follower_ns}/lift_cmd', 10)

        self.create_subscription(
            Odometry, f'{leader_ns}/odom', self._on_leader_odom, 10
        )
        self.leader_x = None
        self.leader_y = None
        self.leader_yaw = None

        self.vx = 0.0
        self.vy = 0.0
        self.wz = 0.0
        self.f_vx = 0.0
        self.f_vy = 0.0
        self.f_wz = 0.0

        self.sequence = self._load_sequence(seq_file)

        self.create_timer(1.0 / self.publish_hz, self._publish_live)

        self.get_logger().info(
            f'keyboard_pair_demo_node started — D={self.D:.2f}m '
            f'v_max={self.v_max:.2f} w_max={self.w_max:.2f} '
            f'sequence steps={len(self.sequence)}'
        )
        self._print_help()

    def _load_sequence(self, override_path):
        try:
            path = override_path
            if not path:
                pkg_share = get_package_share_directory('apro_teleop')
                path = os.path.join(pkg_share, 'config', 'demo_sequence.yaml')
            with open(path, 'r') as f:
                data = yaml.safe_load(f)
            return data.get('sequence', []) or []
        except Exception as e:
            self.get_logger().warning(f'sequence load failed: {e}')
            return []

    def _on_leader_odom(self, msg):
        p = msg.pose.pose.position
        self.leader_x = p.x
        self.leader_y = p.y
        self.leader_yaw = yaw_from_quat(msg.pose.pose.orientation)

    def _print_help(self):
        bar = '=' * 60
        sys.stdout.write(
            f'\r\n{bar}\r\n  MODE: {self.mode}   scale={self.scale:.2f}   '
            f'D={self.D:.2f}m   '
            f'follower_vx={self.follower_vx_scale:.2f} '
            f'follower_vy={self.follower_vy_scale:.2f}\r\n'
        )
        if self.mode == 'COMBO':
            sys.stdout.write(
                '  w/s: forward/back   a/d: strafe L/R\r\n'
                '  q/e: pair rotate L/R   z/c: scale -/+\r\n'
                '  1/2: lift/lower (both)   space: STOP\r\n'
                "  ,/.: follower_vx -/+   ;/': follower_vy -/+\r\n"
                '  Enter: run sequence   m: -> FOLLOWER\r\n'
            )
        else:
            sys.stdout.write(
                '  i/k: follower fwd/back   j/l: follower strafe L/R\r\n'
                '  u/o: follower self-rotate L/R\r\n'
                '  space: STOP   m: -> COMBO\r\n'
            )
        sys.stdout.write(bar + '\r\n')
        sys.stdout.flush()

    def _build_combo_twists(self):
        # follower 의 vx, vy 에만 HW 캘리브레이션 scale 적용. wz 는 양쪽 동일
        # (페어 yaw 동기화 유지 — 회전 보정 비대칭하면 페어 비틀림).
        leader = Twist()
        follower = Twist()
        s = self.scale
        wz_s = self.wz * s
        leader.linear.x = self.vx * s
        follower.linear.x = self.vx * s * self.follower_vx_scale
        leader.linear.y = self.vy * s - wz_s * self.D / 2.0
        follower.linear.y = (self.vy * s + wz_s * self.D / 2.0) * self.follower_vy_scale
        leader.angular.z = wz_s
        follower.angular.z = wz_s
        return leader, follower

    def _publish_live(self):
        if self.mode == 'COMBO':
            leader, follower = self._build_combo_twists()
        else:
            leader = Twist()
            follower = Twist()
            follower.linear.x = self.f_vx * self.follower_vx_scale
            follower.linear.y = self.f_vy * self.follower_vy_scale
            follower.angular.z = self.f_wz
        self.pub_leader_cmd.publish(leader)
        self.pub_follower_cmd.publish(follower)

    def _stop(self):
        self.vx = self.vy = self.wz = 0.0
        self.f_vx = self.f_vy = self.f_wz = 0.0

    def _publish_lift(self, state):
        msg = Bool()
        msg.data = state
        self.pub_leader_lift.publish(msg)
        self.pub_follower_lift.publish(msg)
        sys.stdout.write(f"  >> {'LIFT' if state else 'LOWER'}\r\n")
        sys.stdout.flush()

    def _toggle_mode(self):
        self._stop()
        self.mode = 'FOLLOWER' if self.mode == 'COMBO' else 'COMBO'
        self._print_help()

    def handle_key(self, key):
        if key == 'm' or key == 'M':
            self._toggle_mode()
            return False
        if key == ' ':
            self._stop()
            sys.stdout.write('  >> STOP\r\n')
            sys.stdout.flush()
            return False
        if key == '\x03':
            return True
        if self.mode == 'COMBO':
            self._handle_combo_key(key)
        else:
            self._handle_follower_key(key)
        return False

    def _handle_combo_key(self, key):
        v = self.v_max
        w = self.w_max
        if key == 'w':
            self.vx, self.vy, self.wz = v, 0.0, 0.0
        elif key == 's':
            self.vx, self.vy, self.wz = -v, 0.0, 0.0
        elif key == 'a':
            self.vx, self.vy, self.wz = 0.0, v, 0.0
        elif key == 'd':
            self.vx, self.vy, self.wz = 0.0, -v, 0.0
        elif key == 'q':
            self.vx, self.vy, self.wz = 0.0, 0.0, w
        elif key == 'e':
            self.vx, self.vy, self.wz = 0.0, 0.0, -w
        elif key == 'z':
            self.scale = max(0.1, self.scale - self.speed_step)
            sys.stdout.write(f'  scale={self.scale:.2f}\r\n')
            sys.stdout.flush()
        elif key == 'c':
            self.scale = min(2.0, self.scale + self.speed_step)
            sys.stdout.write(f'  scale={self.scale:.2f}\r\n')
            sys.stdout.flush()
        elif key == '1':
            self._publish_lift(True)
        elif key == '2':
            self._publish_lift(False)
        elif key == ',':
            self.follower_vx_scale = max(0.1, self.follower_vx_scale - self.follower_scale_step)
            sys.stdout.write(f'  follower_vx_scale={self.follower_vx_scale:.2f}\r\n')
            sys.stdout.flush()
        elif key == '.':
            self.follower_vx_scale = min(2.0, self.follower_vx_scale + self.follower_scale_step)
            sys.stdout.write(f'  follower_vx_scale={self.follower_vx_scale:.2f}\r\n')
            sys.stdout.flush()
        elif key == ';':
            self.follower_vy_scale = max(0.1, self.follower_vy_scale - self.follower_scale_step)
            sys.stdout.write(f'  follower_vy_scale={self.follower_vy_scale:.2f}\r\n')
            sys.stdout.flush()
        elif key == "'":
            self.follower_vy_scale = min(2.0, self.follower_vy_scale + self.follower_scale_step)
            sys.stdout.write(f'  follower_vy_scale={self.follower_vy_scale:.2f}\r\n')
            sys.stdout.flush()
        elif key in ('\r', '\n'):
            self.run_sequence()

    def _handle_follower_key(self, key):
        v = self.v_max * self.follower_align_scale
        w = self.w_max * self.follower_align_scale
        if key == 'i':
            self.f_vx, self.f_vy, self.f_wz = v, 0.0, 0.0
        elif key == 'k':
            self.f_vx, self.f_vy, self.f_wz = -v, 0.0, 0.0
        elif key == 'j':
            self.f_vx, self.f_vy, self.f_wz = 0.0, v, 0.0
        elif key == 'l':
            self.f_vx, self.f_vy, self.f_wz = 0.0, -v, 0.0
        elif key == 'u':
            self.f_vx, self.f_vy, self.f_wz = 0.0, 0.0, w
        elif key == 'o':
            self.f_vx, self.f_vy, self.f_wz = 0.0, 0.0, -w

    # ---------- 시퀀스 ----------

    def run_sequence(self):
        if not self.sequence:
            sys.stdout.write('  sequence empty (yaml 로드 실패)\r\n')
            sys.stdout.flush()
            return
        if self.leader_x is None:
            sys.stdout.write('  leader /odom 미수신 — wheel_odom_node 가동 확인\r\n')
            sys.stdout.flush()
            return

        sys.stdout.write('\r\n>>> SEQUENCE START (Space=abort) <<<\r\n')
        sys.stdout.flush()
        self._stop()

        aborted = False
        for i, step in enumerate(self.sequence):
            action = step.get('action', '')
            value = float(step.get('value', 0.0))
            speed = step.get('speed', None)
            sys.stdout.write(f'  [{i + 1}/{len(self.sequence)}] {action} {value}\r\n')
            sys.stdout.flush()
            aborted = self._exec_step(action, value, speed)
            if aborted:
                break
            self._sleep_zero(self.pause_s)

        self._stop()
        self._publish_live()
        sys.stdout.write(f"\r\n>>> SEQUENCE {'ABORTED' if aborted else 'END'} <<<\r\n")
        sys.stdout.flush()

    def _exec_step(self, action, value, speed):
        if action == 'forward':
            return self._move_xy('x', +1.0, value, speed)
        if action == 'backward':
            return self._move_xy('x', -1.0, value, speed)
        if action == 'strafe_left':
            return self._move_xy('y', +1.0, value, speed)
        if action == 'strafe_right':
            return self._move_xy('y', -1.0, value, speed)
        if action == 'rotate_left':
            return self._rotate(+1.0, value, speed)
        if action == 'rotate_right':
            return self._rotate(-1.0, value, speed)
        if action == 'lift':
            self._publish_lift(True)
            return self._sleep_zero(self.lift_settle_s)
        if action == 'lower':
            self._publish_lift(False)
            return self._sleep_zero(self.lift_settle_s)
        if action == 'pause':
            return self._sleep_zero(value)
        sys.stdout.write(f'  ! unknown action: {action}\r\n')
        sys.stdout.flush()
        return False

    def _move_xy(self, axis, sign, distance, speed):
        v = float(speed) if speed else self.v_max
        v *= sign
        x0, y0 = self.leader_x, self.leader_y
        timeout = (distance / abs(v)) * self.timeout_factor if v else 0.0
        t0 = self.get_clock().now()

        leader, follower = Twist(), Twist()
        if axis == 'x':
            leader.linear.x = v
            follower.linear.x = v
        else:
            leader.linear.y = v
            follower.linear.y = v

        period = 1.0 / self.publish_hz
        while rclpy.ok():
            rclpy.spin_once(self, timeout_sec=0.0)
            if _peek_abort(self.tty_settings):
                return True
            traveled = math.hypot(self.leader_x - x0, self.leader_y - y0)
            elapsed = (self.get_clock().now() - t0).nanoseconds * 1e-9
            if traveled >= distance:
                return False
            if elapsed > timeout:
                sys.stdout.write(f'  ! timeout (traveled {traveled:.2f}m / target {distance:.2f}m)\r\n')
                sys.stdout.flush()
                return False
            self.pub_leader_cmd.publish(leader)
            self.pub_follower_cmd.publish(follower)
            _sleep(period)

    def _rotate(self, sign, angle_deg, speed):
        w = float(speed) if speed else self.w_max
        w *= sign
        target = math.radians(abs(angle_deg))
        yaw_prev = self.leader_yaw
        accumulated = 0.0
        timeout = (target / abs(w)) * self.timeout_factor if w else 0.0
        t0 = self.get_clock().now()

        leader, follower = Twist(), Twist()
        leader.angular.z = w
        follower.angular.z = w
        leader.linear.y = -w * self.D / 2.0
        follower.linear.y = +w * self.D / 2.0

        period = 1.0 / self.publish_hz
        while rclpy.ok():
            rclpy.spin_once(self, timeout_sec=0.0)
            if _peek_abort(self.tty_settings):
                return True
            dyaw = self.leader_yaw - yaw_prev
            dyaw = math.atan2(math.sin(dyaw), math.cos(dyaw))
            accumulated += abs(dyaw)
            yaw_prev = self.leader_yaw
            elapsed = (self.get_clock().now() - t0).nanoseconds * 1e-9
            if accumulated >= target:
                return False
            if elapsed > timeout:
                sys.stdout.write(
                    f'  ! timeout (rotated {math.degrees(accumulated):.1f}° / target {angle_deg:.1f}°)\r\n'
                )
                sys.stdout.flush()
                return False
            self.pub_leader_cmd.publish(leader)
            self.pub_follower_cmd.publish(follower)
            _sleep(period)

    def _sleep_zero(self, seconds):
        z = Twist()
        t0 = self.get_clock().now()
        period = 1.0 / self.publish_hz
        while rclpy.ok():
            rclpy.spin_once(self, timeout_sec=0.0)
            if _peek_abort(self.tty_settings):
                return True
            elapsed = (self.get_clock().now() - t0).nanoseconds * 1e-9
            if elapsed >= seconds:
                return False
            self.pub_leader_cmd.publish(z)
            self.pub_follower_cmd.publish(z)
            _sleep(period)


def _sleep(seconds):
    end = select.select([], [], [], seconds)
    return end


def _peek_abort(tty_settings):
    """시퀀스 중 Space/Ctrl-C 만 abort 신호로 사용."""
    tty.setraw(sys.stdin.fileno())
    rlist, _, _ = select.select([sys.stdin], [], [], 0.0)
    key = sys.stdin.read(1) if rlist else ''
    termios.tcsetattr(sys.stdin, termios.TCSADRAIN, tty_settings)
    return key in (' ', '\x03')


def get_key(tty_settings, timeout=0.1):
    tty.setraw(sys.stdin.fileno())
    rlist, _, _ = select.select([sys.stdin], [], [], timeout)
    key = sys.stdin.read(1) if rlist else ''
    termios.tcsetattr(sys.stdin, termios.TCSADRAIN, tty_settings)
    return key


def main(args=None):
    rclpy.init(args=args)
    settings = termios.tcgetattr(sys.stdin)
    node = KeyboardPairDemoNode(settings)
    try:
        while rclpy.ok():
            rclpy.spin_once(node, timeout_sec=0.0)
            key = get_key(settings, timeout=0.05)
            if key and node.handle_key(key):
                break
    except KeyboardInterrupt:
        pass
    finally:
        z = Twist()
        try:
            node.pub_leader_cmd.publish(z)
            node.pub_follower_cmd.publish(z)
        except Exception:
            pass
        termios.tcsetattr(sys.stdin, termios.TCSADRAIN, settings)
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
