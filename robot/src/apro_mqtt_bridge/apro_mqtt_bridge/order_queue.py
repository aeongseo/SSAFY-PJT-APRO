"""Order 큐 + dedup + in-flight 추적 (S14P31A109-287).

서버는 입/출차 1건당 4개 Order(move/lift/move/lower)를 연속 publish 한다.
로봇은 각 Order를 동시에 실행할 수 없으므로 큐에 적재해 두고,
in-flight 가 완료되면 다음을 dispatch 해야 한다.

특징:
- seq 기준 정렬 push (네트워크 도착 순서가 어긋나도 복원)
- orderId 기반 dedup (MQTT QoS=1 중복 수신 방지, 최근 32개)
- in-flight 추적 1개 (동시 실행 X)
"""
from collections import deque
from typing import Deque, Optional

from apro_mqtt_bridge.vda5050_schemas import Order


class OrderQueue:
    def __init__(self, dedup_capacity: int = 32):
        self._queue: Deque[Order] = deque()
        self._seen_order_ids: Deque[str] = deque(maxlen=dedup_capacity)
        self._in_flight: Optional[Order] = None

    def push(self, order: Order) -> bool:
        """큐에 적재. seq 오름차순으로 정렬 삽입.

        Returns:
            False if duplicate orderId (already seen), True otherwise.
        """
        if order.orderId in self._seen_order_ids:
            return False
        self._seen_order_ids.append(order.orderId)

        # seq 오름차순 정렬 삽입 (서버는 작은 seq 먼저 실행되도록 발행)
        for i, existing in enumerate(self._queue):
            if order.seq < existing.seq:
                self._queue.insert(i, order)
                return True
        self._queue.append(order)
        return True

    @property
    def in_flight(self) -> Optional[Order]:
        return self._in_flight

    @property
    def pending_count(self) -> int:
        return len(self._queue)

    def pop_next(self) -> Optional[Order]:
        """in-flight 가 없고 큐에 항목이 있으면 pop & in-flight set.

        Returns:
            The Order to dispatch, or None if queue is empty or in-flight is busy.
        """
        if self._in_flight is not None:
            return None
        if not self._queue:
            return None
        self._in_flight = self._queue.popleft()
        return self._in_flight

    def mark_done(self) -> Optional[Order]:
        """현재 in-flight 를 완료 처리하고 비움.

        Returns:
            The completed Order, or None if no in-flight.
        """
        completed = self._in_flight
        self._in_flight = None
        return completed
