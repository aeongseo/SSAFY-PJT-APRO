"""
VDA5050 Order를 MQTT 브로커를 통해 로봇에 발행하는 모듈.

토픽 형식: uagv/v2/apro/{robot_code}/order
  - uagv       : VDA5050 표준 네임스페이스
  - v2         : 프로토콜 버전 (VDA5050 2.0)
  - apro       : 프로젝트 네임스페이스 (API 명세 8-2 변경 반영)
  - {robot_code} : 로봇 식별자 (예: robot1)
  - order      : 메시지 종류

페이로드: VDA5050Order.to_mqtt_payload() 반환 JSON 문자열 (UTF-8 인코딩)
"""

import logging

import aiomqtt

logger = logging.getLogger(__name__)

# VDA5050 order 토픽 경로 — API 명세 8-2에서 apro 네임스페이스 추가됨
# state/ack 토픽과 동일한 경로 구조: uagv/v2/apro/{robot_code}/...
ORDER_TOPIC = "uagv/v2/apro/{robot_code}/order"

# VDA5050 instantAction 토픽 경로 — E-stop/Resume 등 즉시 명령에 사용 (API 명세 8-3)
INSTANT_ACTION_TOPIC = "uagv/v2/apro/{robot_code}/instantAction"


async def publish_order(
    client: aiomqtt.Client,
    robot_code: str,
    payload: str,
) -> None:
    """
    직렬화된 VDA5050 Order JSON을 MQTT 브로커를 통해 로봇에 발행한다.

    aiomqtt.Client.publish()는 코루틴이므로 반드시 await와 함께 호출해야 한다.
    브로커 연결이 끊겨 있거나 발행에 실패하면 aiomqtt.MqttError가 발생한다.
    호출자가 예외를 처리해 재시도 또는 태스크 취소를 결정한다.

    Args:
        client    : 이미 연결된 aiomqtt.Client 인스턴스 (app.state.mqtt)
        robot_code: 로봇 식별 코드 (예: "robot1"). 토픽 경로에 삽입된다.
        payload   : VDA5050Order.to_mqtt_payload() 반환 JSON 문자열

    Raises:
        aiomqtt.MqttError: 브로커 연결 실패 또는 메시지 발행 오류 시
    """
    topic = ORDER_TOPIC.format(robot_code=robot_code)

    try:
        # QoS=1: 브로커가 최소 1회 수신 보장 (at-least-once)
        # VDA5050 order는 유실되면 로봇이 동작하지 않으므로 QoS 0은 사용하지 않는다.
        await client.publish(topic, payload=payload.encode("utf-8"), qos=1)
        logger.info("[MQTT] publish 성공 | topic=%s", topic)
    except aiomqtt.MqttError as e:
        # 브로커 연결 끊김, 타임아웃 등 MQTT 수준 오류
        logger.error("[MQTT] publish 실패 | topic=%s | error=%s", topic, e)
        raise
    except Exception as e:
        # 인코딩 오류 등 예상치 못한 오류
        logger.error("[MQTT] publish 중 예외 발생 | topic=%s | error=%s", topic, e)
        raise


async def publish_instant_action(
    client: aiomqtt.Client,
    robot_code: str,
    payload: str,
) -> None:
    """
    VDA5050 instantAction JSON을 MQTT 브로커를 통해 로봇에 발행한다.

    instantAction은 로봇이 현재 실행 중인 order와 무관하게 즉시 처리하는 명령이다.
    E-stop(startPause)과 Resume(stopPause)이 이 채널을 통해 전송된다.

    QoS=2를 사용해 명령이 정확히 1회 전달됨을 보장한다 (VDA5050 권고).
    브로커 연결이 끊겨 있거나 발행에 실패하면 aiomqtt.MqttError가 발생하며,
    호출자가 예외를 처리해 에러 응답을 반환하거나 재시도를 결정한다.

    Args:
        client    : 이미 연결된 aiomqtt.Client 인스턴스 (app.state.mqtt)
        robot_code: 로봇 식별 코드 (예: "robot1"). 토픽 경로에 삽입된다.
        payload   : VDA5050InstantAction.to_mqtt_payload() 반환 JSON 문자열

    Raises:
        aiomqtt.MqttError: 브로커 연결 실패 또는 메시지 발행 오류 시
    """
    topic = INSTANT_ACTION_TOPIC.format(robot_code=robot_code)

    try:
        # QoS=2: E-stop/Resume은 중복 실행도 위험하므로 exactly-once 전달을 보장한다 (VDA5050 권고).
        await client.publish(topic, payload=payload.encode("utf-8"), qos=2)
        logger.info("[MQTT] instantAction publish 성공 | topic=%s", topic)
    except aiomqtt.MqttError as e:
        logger.error("[MQTT] instantAction publish 실패 | topic=%s | error=%s", topic, e)
        raise
    except Exception as e:
        logger.error("[MQTT] instantAction publish 중 예외 발생 | topic=%s | error=%s", topic, e)
        raise
