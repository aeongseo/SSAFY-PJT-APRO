"""APRO MQTT bridge — ROS2 ↔ VDA5050 MQTT broker (S14P31A109-118).

PoC scope (1차 commit):
  - MQTT connect + LWT 등록 + connection topic (8-4) publish (ONLINE/OFFLINE/LWT)
  - state topic (8-1) 1Hz 더미 publish (실 데이터 통합은 다음 commit)
  - order, instantAction 구독 (받기만, 실제 변환은 다음 commit)

다음 commit 예정:
  - state_aggregator: /odom, /follower/status, /robot_status, /wheel_omega 통합
  - order_translator: nodes/edges → apro_interfaces/WaypointPath 변환
  - instantAction handler: estop → /estop_cmd
  - error_collector: 6종 에러 수집
"""
import json
from typing import Optional

import paho.mqtt.client as mqtt
import rclpy
from rclpy.node import Node

from apro_mqtt_bridge.vda5050_schemas import (
    AgvPosition,
    ConnectionState,
    RobotStatus,
    build_connection_payload,
    build_state_payload,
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
        self.declare_parameter('state_publish_hz', 1.0)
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

        # ── State cache (다음 commit에서 aggregator로 분리) ──
        self._agv_position = AgvPosition(mapId=self.default_map_id)
        self._driving = False
        self._paused = False
        self._robot_status = RobotStatus.IDLE
        self._current_task_id: Optional[int] = None

        # ── MQTT client ──
        self.client = mqtt.Client(client_id=f"apro-{self.robot_code}",
                                  clean_session=True)
        self.client.on_connect = self._on_mqtt_connect
        self.client.on_disconnect = self._on_mqtt_disconnect
        self.client.on_message = self._on_mqtt_message

        # LWT 등록 — 반드시 connect() 이전 (fake_robot_lwt.py 패턴 동일)
        lwt_payload = json.dumps(build_connection_payload(
            self.robot_code, header_id=0,
            state=ConnectionState.CONNECTIONBROKEN,
        ))
        self.client.will_set(
            topic_connection(self.robot_code),
            payload=lwt_payload, qos=1, retain=True,
        )

        # 비동기 연결 (background loop)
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
            # ONLINE publish (retain=True)
            self._hid_conn += 1
            payload = json.dumps(build_connection_payload(
                self.robot_code, self._hid_conn, ConnectionState.ONLINE,
            ))
            client.publish(topic_connection(self.robot_code),
                           payload, qos=1, retain=True)

            # order / instantAction 구독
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
            # TODO (next commit): order_translator로 위임
            self.get_logger().info(
                f'RX order (TODO translate): orderId={data.get("orderId")}, '
                f'taskType={data.get("taskType")}, '
                f'nodes={len(data.get("nodes", []))}'
            )
        elif msg.topic == topic_instant_action(self.robot_code):
            # TODO (next commit): instantAction handler로 위임
            actions = data.get('instantActions', [])
            self.get_logger().warning(
                f'RX instantAction (TODO handle): {len(actions)} actions'
            )

    # ─────────────── State publish (1Hz 더미) ───────────────

    def _publish_state(self):
        self._hid_state += 1
        payload = json.dumps(build_state_payload(
            robot_code=self.robot_code,
            header_id=self._hid_state,
            position=self._agv_position,
            driving=self._driving,
            paused=self._paused,
            robot_status=self._robot_status,
            current_task_id=self._current_task_id,
            last_ack=None,
            errors=[],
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
