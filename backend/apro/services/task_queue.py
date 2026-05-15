"""
Aging 기반 우선순위 태스크 큐.

내부 저장소로 list를 사용하고, dequeue 시점에 effective_priority()를
전체 항목에 대해 재계산(O(n) min-scan)해 우선순위를 결정한다.

PriorityQueue(min-heap)는 삽입 시점의 우선순위로 고정 정렬되므로
시간에 따라 변하는 Aging 값을 반영할 수 없어 채택하지 않았다.
로봇 1대당 큐 크기는 수 개 수준이므로 O(n) 스캔의 성능 부담은 무시 가능하다.
"""

import asyncio
from dataclasses import dataclass, field

import time

from services.priority_policy import (
    BASE_PRIORITY_ENTRY,
    BASE_PRIORITY_EXIT,
    effective_priority,
)


@dataclass
class QueuedTask:
    """
    큐에 저장되는 태스크 항목.

    base_priority : 태스크 유형별 초기 우선순위 (출차=0, 입차=10)
    enqueued_at   : 큐 삽입 시각 (Unix timestamp) — Aging 계산 기준점
    task_type     : "entry" | "exit"
    record_id     : parking_record.id
    attempts      : dispatcher 재시도 횟수 (INFRA-294). MAX_DISPATCH_ATTEMPTS 한도 검사용.
    """
    base_priority: int
    enqueued_at:   float
    task_type:     str
    record_id:     int
    attempts:      int = 0

    def current_priority(self) -> float:
        """현재 시각 기준 aging이 적용된 실효 우선순위."""
        return effective_priority(self.base_priority, self.enqueued_at)


class TaskQueue:
    """
    Aging 기반 우선순위 큐.

    내부적으로 asyncio.Queue(일반 FIFO)에 항목을 보관하고,
    dequeue_by_aging()에서 전체 항목을 순회해 실효 우선순위가
    가장 낮은(= 가장 먼저 처리돼야 할) 항목을 꺼낸다.

    asyncio.PriorityQueue 대신 이 방식을 택한 이유:
      PriorityQueue는 삽입 시점의 우선순위로 고정 정렬되므로
      시간이 지나면서 변하는 Aging 값을 반영할 수 없다.
    """

    def __init__(self) -> None:
        self._items: list[QueuedTask] = []
        self._lock = asyncio.Lock()

    # ── 삽입 ──────────────────────────────────────────────────────────────────

    async def enqueue_entry(self, record_id: int) -> None:
        """입차 요청을 큐에 넣는다."""
        async with self._lock:
            self._items.append(QueuedTask(
                base_priority=BASE_PRIORITY_ENTRY,
                enqueued_at=time.time(),
                task_type="entry",
                record_id=record_id,
            ))

    async def enqueue_exit(self, record_id: int) -> None:
        """출차 요청을 큐에 넣는다. 기본 우선순위가 입차보다 높다."""
        async with self._lock:
            self._items.append(QueuedTask(
                base_priority=BASE_PRIORITY_EXIT,
                enqueued_at=time.time(),
                task_type="exit",
                record_id=record_id,
            ))

    # ── dispatcher requeue 용 (INFRA-294) ─────────────────────────────
    # 이미 attempts / enqueued_at 이 채워진 QueuedTask 를 그대로 다시 넣는다.
    # 일반 enqueue_entry / enqueue_exit 는 새 QueuedTask 를 만들어 attempts=0 으로
    # 초기화하므로 dispatcher 의 재시도 한도 계산이 깨진다.
    async def enqueue_existing(self, task: "QueuedTask") -> None:
        async with self._lock:
            self._items.append(task)

    # ── emergency 재할당용 큐 앞단 삽입 ─────────────────────────────
    # 큐 자료구조는 그대로 list 이지만 aging-min-priority 정책상
    # enqueued_at 을 매우 작은 값(0.0)으로 넣으면 effective_priority 가 크게
    # 음수가 되어 다음 dequeue 에서 가장 먼저 선택된다. → "큐 앞단" 의미가 자연 표현됨.
    async def enqueue_front_entry(self, record_id: int) -> None:
        """emergency 영향 로봇의 입차 태스크를 즉시 재배정 대상으로 큐 앞단에 넣는다."""
        async with self._lock:
            self._items.append(QueuedTask(
                base_priority=BASE_PRIORITY_ENTRY,
                enqueued_at=0.0,
                task_type="entry",
                record_id=record_id,
            ))

    async def enqueue_front_exit(self, record_id: int) -> None:
        """emergency 영향 로봇의 출차 태스크를 즉시 재배정 대상으로 큐 앞단에 넣는다."""
        async with self._lock:
            self._items.append(QueuedTask(
                base_priority=BASE_PRIORITY_EXIT,
                enqueued_at=0.0,
                task_type="exit",
                record_id=record_id,
            ))

    # ── 추출 ──────────────────────────────────────────────────────────────────

    async def dequeue_by_aging(self) -> QueuedTask | None:
        """
        현재 시각 기준 effective_priority가 가장 낮은 항목을 꺼낸다.
        큐가 비어 있으면 None을 반환한다.
        """
        async with self._lock:
            if not self._items:
                return None
            best = min(self._items, key=lambda t: t.current_priority())
            self._items.remove(best)
            return best

    # ── 상태 조회 ─────────────────────────────────────────────────────────────

    def empty(self) -> bool:
        return len(self._items) == 0

    def size(self) -> int:
        return len(self._items)


class RobotQueueManager:
    """
    로봇별 우선순위 큐를 관리한다.

    각 로봇은 독립적인 TaskQueue를 가지며,
    서버는 요청 시점에 로봇을 선택하고 해당 로봇의 큐에 태스크를 등록한다.
    dispatcher는 각 로봇의 큐를 순회하며 idle 상태인 로봇의 태스크를 처리한다.
    """

    def __init__(self) -> None:
        self._queues: dict[str, TaskQueue] = {}
        # 로봇 선택(select_best_robot) 과 큐 등록(enqueue) 구간을 직렬화하기 위한 락.
        # 라우터에서 `async with rqm.assignment_lock:` 으로 select+enqueue 전체를 감싸 동시 요청 간 인터리빙을 차단한다.
        self.assignment_lock = asyncio.Lock()

    def queue_size(self, robot_code: str) -> int:
        """
        특정 로봇 큐에 현재 대기 중인 항목 수를 반환한다.
        큐가 아직 생성되지 않았으면 0.

        select_best_robot() 의 점수 보정에 사용되어, 이미 큐에 쌓인 작업이
        있는 로봇이 추가 선택되는 일을 막는다.
        """
        q = self._queues.get(robot_code)
        return q.size() if q else 0

    def _get_or_create(self, robot_code: str) -> TaskQueue:
        if robot_code not in self._queues:
            self._queues[robot_code] = TaskQueue()
        return self._queues[robot_code]

    async def enqueue_entry(self, robot_code: str, record_id: int) -> None:
        """특정 로봇의 큐에 입차 태스크를 등록한다."""
        await self._get_or_create(robot_code).enqueue_entry(record_id)

    async def enqueue_exit(self, robot_code: str, record_id: int) -> None:
        """특정 로봇의 큐에 출차 태스크를 등록한다. 입차보다 높은 우선순위로 처리된다."""
        await self._get_or_create(robot_code).enqueue_exit(record_id)

    # emergency 재할당 — 큐 앞단 삽입 진입점
    async def enqueue_front_entry(self, robot_code: str, record_id: int) -> None:
        """입차 태스크를 영향 로봇 큐 앞단에 등록한다 (재할당용)."""
        await self._get_or_create(robot_code).enqueue_front_entry(record_id)

    async def enqueue_front_exit(self, robot_code: str, record_id: int) -> None:
        """출차 태스크를 영향 로봇 큐 앞단에 등록한다 (재할당용)."""
        await self._get_or_create(robot_code).enqueue_front_exit(record_id)

    def get_queue(self, robot_code: str) -> TaskQueue | None:
        """로봇의 큐를 반환한다. 큐가 없으면 None을 반환한다."""
        return self._queues.get(robot_code)

    def all_queues(self) -> dict[str, TaskQueue]:
        """전체 로봇 큐를 반환한다. dispatcher가 순회할 때 사용한다."""
        return self._queues
