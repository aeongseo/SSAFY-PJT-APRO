"""APRO MQTT bridge — ROS2 ↔ VDA5050 MQTT broker.

Scope:
  - MQTT connect + LWT 등록 + connection topic (8-4) ONLINE/OFFLINE/LWT
  - state topic (8-1) 1Hz publish — state_aggregator로 ROS topic 통합
  - order topic (8-2) → OrderQueue → _dispatch_next → /follower/path or /lift_cmd
    (Task 287: 4-task batch 직렬 처리 + lastAck=done)
  - instantAction topic (8-3) → /estop_cmd Bool publish
    (Task 288: startPause=E-stop / stopPause=Resume)
"""
import json
from collections import deque
from typing import Deque, Optional

import paho.mqtt.client as mqtt
import rclpy
from rclpy.node import Node
from rclpy.qos import (
    QoSDurabilityPolicy,
    QoSHistoryPolicy,
    QoSProfile,
    QoSReliabilityPolicy,
)
from std_msgs.msg import Bool

from apro_interfaces.msg import FollowerStatus, WaypointPath

from apro_mqtt_bridge.error_collector import ErrorCollector
from apro_mqtt_bridge.order_queue import OrderQueue
from apro_mqtt_bridge.order_translator import (
    split_path_by_rotate,
    translate_order_to_waypoint_path,
)
from apro_mqtt_bridge.state_aggregator import StateAggregator
from apro_mqtt_bridge.vda5050_schemas import (
    AckType,
    ActionType,
    ConnectionState,
    InstantAction,
    LastAck,
    Order,
    TaskType,
    build_connection_payload,
    build_state_payload,
    utc_iso_now,
)


# ─────────────── Topic templates ───────────────

def topic_state(robot_code: str) -> str:
    return f"uagv/v2/apro/{robot_code}/state"


def topic_order(robot_code: str) -> str:
    return f"uagv/v2/apro/{robot_code}/order"


def topic_instant_action(robot_code: str) -> str:
    return f"uagv/v2/apro/{robot_code}/instantAction"


def topic_connection(robot_code: str) -> str:
    return f"uagv/v2/apro/{robot_code}/connection"


# ─────────────── Node ───────────────

class MqttClientNode(Node):

    def __init__(self):
        super().__init__('mqtt_client_node')

        self.declare_parameter('broker_host', 'k14a109.p.ssafy.io')
        self.declare_parameter('broker_port', 1883)
        self.declare_parameter('keepalive_sec', 30)
        self.declare_parameter('robot_code', 'robot1')
        # state_publish_hz default 10.0 (S14P31A109-304):
        #   1.0 면 task 전환이 100ms~수백 ms 단위라 RECEIVED→DONE→RECEIVED 사이클
        #   안에서 lastAck 가 publish 기회 없이 덮임 → BE 가 done 일부 미수신.
        #   본질 fix 는 _mark_done_and_advance 의 즉시 publish (아래) 이며,
        #   이 hz 상향은 fallback (어떤 경로로든 ack 변경이 publish 누락 시 안전 마진).
        self.declare_parameter('state_publish_hz', 10.0)
        self.declare_parameter('default_map_id', '')

        self.broker_host = str(self.get_parameter('broker_host').value)
        self.broker_port = int(self.get_parameter('broker_port').value)
        self.keepalive = int(self.get_parameter('keepalive_sec').value)
        self.robot_code = str(self.get_parameter('robot_code').value)
        self.state_hz = float(self.get_parameter('state_publish_hz').value)
        self.default_map_id = str(self.get_parameter('default_map_id').value)

        # ── headerId counter (topic별 별도) ──
        self._hid_state = 0
        self._hid_conn = 0

        # ── Task tracking ──
        self._current_task_id: Optional[int] = None
        self._last_ack: Optional[LastAck] = None

        # ── State aggregator (ROS topic → state JSON 필드) ──
        self._aggregator = StateAggregator(
            self, default_map_id=self.default_map_id,
        )

        # ── Error collector (6종 errorType 수집) ──
        self._error_collector = ErrorCollector(self, self._aggregator)

        # ── ROS publishers (order → follower/lift, instantAction → estop) ──
        # path: TRANSIENT_LOCAL — follower (apro_waypoint_follower) 가 TL 로 구독해
        # late-join 도 last order 받게 한다 (QoS 매칭 필수).
        path_qos = QoSProfile(
            reliability=QoSReliabilityPolicy.RELIABLE,
            durability=QoSDurabilityPolicy.TRANSIENT_LOCAL,
            history=QoSHistoryPolicy.KEEP_LAST,
            depth=1,
        )
        self.pub_path = self.create_publisher(WaypointPath, '/follower/path', path_qos)
        self.pub_lift = self.create_publisher(Bool, '/lift_cmd', 10)
        self.pub_estop = self.create_publisher(Bool, '/estop_cmd', 10)

        # ── Order queue (Task 287) — 4-task batch 직렬 처리 ──
        self._queue = OrderQueue()
        self._lift_done_timer = None

        # ── Sub-path queue (Task 304) — order 1개 안의 ROTATE 경계 분할 path 들 ──
        # split_path_by_rotate 결과 중 첫 path 는 즉시 publish, 나머지는 여기 저장.
        # STATE_ARRIVED 마다 pop + publish, 비면 order mark_done.
        self._pending_sub_paths: Deque[WaypointPath] = deque()

        # follower 완료 신호 (move 완료 → done 전환)
        self.create_subscription(
            FollowerStatus, '/follower/status',
            self._on_follower_status, 10,
        )

        # ── MQTT client ──
        self.client = mqtt.Client(client_id=f"apro-{self.robot_code}",
                                  clean_session=True)
        self.client.on_connect = self._on_mqtt_connect
        self.client.on_disconnect = self._on_mqtt_disconnect
        self.client.on_message = self._on_mqtt_message

        # LWT 등록 — 반드시 connect() 이전
        lwt_payload = json.dumps(build_connection_payload(
            self.robot_code, header_id=0,
            state=ConnectionState.CONNECTIONBROKEN,
        ))
        self.client.will_set(
            topic_connection(self.robot_code),
            payload=lwt_payload, qos=1, retain=True,
        )

        self.get_logger().info(
            f'MQTT connecting: {self.broker_host}:{self.broker_port} '
            f'(clientId=apro-{self.robot_code}, keepalive={self.keepalive}s)'
        )
        try:
            self.client.connect(self.broker_host, self.broker_port,
                                keepalive=self.keepalive)
        except Exception as e:
            self.get_logger().error(
                f'MQTT connect failed: {type(e).__name__}: {e}'
            )
            raise
        self.client.loop_start()

        # ── State publish timer ──
        self._state_timer = self.create_timer(
            1.0 / self.state_hz, self._publish_state,
        )

    # ─────────────── MQTT callbacks ───────────────

    def _on_mqtt_connect(self, client, userdata, flags, rc):
        if rc == 0:
            self.get_logger().info('MQTT connected')
            self._hid_conn += 1
            payload = json.dumps(build_connection_payload(
                self.robot_code, self._hid_conn, ConnectionState.ONLINE,
            ))
            client.publish(topic_connection(self.robot_code),
                           payload, qos=1, retain=True)

            client.subscribe(topic_order(self.robot_code), qos=1)
            client.subscribe(topic_instant_action(self.robot_code), qos=2)
            self.get_logger().info(
                f'Subscribed: {topic_order(self.robot_code)}, '
                f'{topic_instant_action(self.robot_code)}'
            )
        else:
            self.get_logger().error(f'MQTT connect failed rc={rc}')

    def _on_mqtt_disconnect(self, client, userdata, rc):
        if rc == 0:
            self.get_logger().info('MQTT disconnected (clean)')
        else:
            self.get_logger().warning(
                f'MQTT disconnect unexpected rc={rc}'
            )

    def _on_mqtt_message(self, client, userdata, msg):
        try:
            data = json.loads(msg.payload.decode('utf-8'))
        except (UnicodeDecodeError, json.JSONDecodeError) as e:
            self.get_logger().error(
                f'MQTT msg parse failed on {msg.topic}: {e}'
            )
            return

        if msg.topic == topic_order(self.robot_code):
            self._handle_order(data)
        elif msg.topic == topic_instant_action(self.robot_code):
            self._handle_instant_action(data)

    # ─────────────── Order handler (8-2) — 큐 적재 only ───────────────

    def _handle_order(self, data: dict):
        try:
            order = Order.from_json(data)
        except (KeyError, ValueError, TypeError) as e:
            self.get_logger().error(
                f'Order parse failed: {type(e).__name__}: {e}'
            )
            return

        # Q11: 서버가 명시한 mapId를 그대로 state.position.mapId에 반영 (label)
        if order.nodes:
            map_id = order.nodes[0].nodePosition.mapId
            if map_id:
                self._aggregator.set_map_id(map_id)

        pushed = self._queue.push(order)
        if not pushed:
            self.get_logger().info(
                f'Duplicate orderId {order.orderId} dropped (QoS=1 redelivery)'
            )
            return

        self.get_logger().info(
            f'Order queued: orderId={order.orderId}, taskId={order.taskId}, '
            f'taskType={order.taskType.value}, seq={order.seq}, '
            f'pending={self._queue.pending_count}'
        )
        self._dispatch_next()

    # ─────────────── Dispatch / done 전환 ───────────────

    def _dispatch_next(self):
        order = self._queue.pop_next()
        if order is None:
            return

        self._current_task_id = order.taskId
        self._error_collector.set_current_task_id(order.taskId)
        self._last_ack = LastAck(
            taskId=order.taskId,
            ackType=AckType.RECEIVED,
            timestamp=utc_iso_now(),
        )

        path, is_move = translate_order_to_waypoint_path(order)
        path.header.stamp = self.get_clock().now().to_msg()
        path.header.frame_id = 'map'

        if is_move:
            # Task 304: ROTATE 경계로 분할 → 각 sub-path 가 단일 segment 추종.
            # pure pursuit lookahead 가 코너 너머 segment 로 보간되는 발산 방지.
            sub_paths = split_path_by_rotate(path)
            first = sub_paths[0]
            self._pending_sub_paths = deque(sub_paths[1:])
            self.pub_path.publish(first)
            self.get_logger().info(
                f'Dispatch → /follower/path: orderId={order.orderId}, '
                f'{len(first.waypoints)} waypoints '
                f'(sub-path 1/{len(sub_paths)}), reverse={first.reverse}'
            )
        else:
            lift_msg = Bool()
            lift_msg.data = (order.taskType == TaskType.LIFT)
            self.pub_lift.publish(lift_msg)
            self.get_logger().info(
                f'Dispatch {order.taskType.value} → /lift_cmd={lift_msg.data}'
            )
            # 펌웨어가 lift 완료 신호를 발행하지 않으므로 (can.c 0x210 data[2]=0 고정)
            # ramp 시간(90°×5ms=450ms) + 마진 150ms = 600ms 타이머로 done 전환.
            self._lift_done_timer = self.create_timer(
                0.6, self._on_lift_done_timeout,
            )

    def _on_follower_status(self, msg: FollowerStatus):
        in_flight = self._queue.in_flight
        if in_flight is None or in_flight.taskType != TaskType.MOVE:
            return
        if msg.order_id != in_flight.orderId:
            return
        if msg.state != FollowerStatus.STATE_ARRIVED:
            return

        # Task 304: 같은 order 의 남은 sub-path 가 있으면 다음 발행 (order 계속 진행).
        if self._pending_sub_paths:
            next_sub = self._pending_sub_paths.popleft()
            next_sub.header.stamp = self.get_clock().now().to_msg()
            self.pub_path.publish(next_sub)
            self.get_logger().info(
                f'Next sub-path → /follower/path: orderId={next_sub.order_id}, '
                f'{len(next_sub.waypoints)} waypoints, '
                f'remaining_sub_paths={len(self._pending_sub_paths)}'
            )
            return

        # 모든 sub-path 완료 → order 완료 처리.
        self._mark_done_and_advance()

    def _on_lift_done_timeout(self):
        if self._lift_done_timer is not None:
            self._lift_done_timer.cancel()
            self.destroy_timer(self._lift_done_timer)
            self._lift_done_timer = None
        self._mark_done_and_advance()

    def _mark_done_and_advance(self):
        completed = self._queue.mark_done()
        if completed is not None:
            self._last_ack = LastAck(
                taskId=completed.taskId,
                ackType=AckType.DONE,
                timestamp=utc_iso_now(),
            )
            self.get_logger().info(
                f'Task done: orderId={completed.orderId}, '
                f'taskId={completed.taskId}, pending={self._queue.pending_count}'
            )
            # S14P31A109-304: 다음 _dispatch_next 가 _last_ack 를 RECEIVED(next)
            # 로 덮기 전에 DONE state 를 즉시 publish. 그렇지 않으면 BE 가 done
            # 일부 미수신 → robots.current_node_id 갱신 누락 → standby 자동
            # 복귀 task 미생성.
            self._publish_state()
        self._dispatch_next()

    # ─────────────── InstantAction handler (8-3) ───────────────

    def _handle_instant_action(self, data: dict):
        """instantAction 수신 처리 (Task 288).

        서버 명세 (backend/apro/vda5050/instant_action.py):
          - startPause = E-stop  → /estop_cmd Bool(True)
          - stopPause  = Resume  → /estop_cmd Bool(False)

        큐 정책: pause/resume 사이에도 OrderQueue in-flight·pending 을 유지한다
        (VDA5050 spec — pause 는 일시정지). resume 이후 follower/lift 노드가
        이어서 동작을 재개하는 로직은 본 Task 범위 밖.
        """
        actions = data.get('instantActions', [])
        for action_data in actions:
            try:
                action = InstantAction.from_json(action_data)
            except (KeyError, ValueError) as e:
                self.get_logger().error(
                    f'InstantAction parse failed: {type(e).__name__}: {e}'
                )
                continue

            if action.actionType == ActionType.START_PAUSE:
                self.pub_estop.publish(Bool(data=True))
                self.get_logger().warning(
                    f'instantAction startPause (E-stop) → /estop_cmd=True '
                    f'(actionId={action.actionId[:8]}, blocking={action.blockingType})'
                )
            elif action.actionType == ActionType.STOP_PAUSE:
                self.pub_estop.publish(Bool(data=False))
                self.get_logger().warning(
                    f'instantAction stopPause (Resume) → /estop_cmd=False '
                    f'(actionId={action.actionId[:8]}, blocking={action.blockingType})'
                )
            else:
                self.get_logger().warning(
                    f'instantAction {action.actionType.value} 미지원 (drop)'
                )

    # ─────────────── State publish (1Hz, aggregator 기반) ───────────────

    def _publish_state(self):
        self._hid_state += 1
        payload = json.dumps(build_state_payload(
            robot_code=self.robot_code,
            header_id=self._hid_state,
            position=self._aggregator.position,
            driving=self._aggregator.driving,
            paused=self._aggregator.paused,
            robot_status=self._aggregator.robot_status,
            current_task_id=self._current_task_id,
            last_ack=self._last_ack,
            errors=self._error_collector.current_errors(),
            node_states=[],
            edge_states=[],
        ))
        self.client.publish(topic_state(self.robot_code),
                            payload, qos=1, retain=True)

    # ─────────────── Cleanup ───────────────

    def destroy_node(self):
        try:
            self._hid_conn += 1
            offline = json.dumps(build_connection_payload(
                self.robot_code, self._hid_conn, ConnectionState.OFFLINE,
            ))
            self.client.publish(topic_connection(self.robot_code),
                                offline, qos=1, retain=True)
            self.client.loop_stop()
            self.client.disconnect()
        except Exception:
            pass
        super().destroy_node()


def main(args=None):
    rclpy.init(args=args)
    node = MqttClientNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == '__main__':
    main()
