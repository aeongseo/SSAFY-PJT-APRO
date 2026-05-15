"""dispatcher 재시도 한도 단위 테스트 (INFRA-294).

`_requeue` 가 attempts 카운터를 증가시키고 MAX_DISPATCH_ATTEMPTS 도달 시
큐에 다시 넣지 않는지 확인한다. _tick 전체를 돌리진 않고 _requeue 단독을
테스트 — dispatcher 의 분기 로직만 검증하는 게 목표.
"""
from __future__ import annotations

import pytest

from services.dispatcher import MAX_DISPATCH_ATTEMPTS, _requeue
from services.task_queue import QueuedTask, RobotQueueManager


@pytest.mark.asyncio
async def test_requeue_first_failure_keeps_task_with_attempts_1():
    """첫 실패 — attempts=0 → 1 로 올라가 다시 큐에 들어간다."""
    rqm = RobotQueueManager()
    await rqm.enqueue_entry("robot1", record_id=42)
    task = await rqm.get_queue("robot1").dequeue_by_aging()
    assert task is not None and task.attempts == 0

    await _requeue(rqm, "robot1", task)

    queue = rqm.get_queue("robot1")
    assert queue.size() == 1
    re_task = await queue.dequeue_by_aging()
    assert re_task.attempts == 1
    assert re_task.record_id == 42
    assert re_task.task_type == "entry"
    # enqueued_at 은 원본 유지 (aging 정책 보존)
    assert re_task.enqueued_at == task.enqueued_at


@pytest.mark.asyncio
async def test_requeue_within_limit_increments_attempts():
    rqm = RobotQueueManager()
    await rqm.enqueue_exit("robot1", record_id=7)
    task = await rqm.get_queue("robot1").dequeue_by_aging()

    # MAX-1 번까지 재시도 — 매번 큐에 남아 있어야 한다.
    for expected_attempts in range(1, MAX_DISPATCH_ATTEMPTS):
        await _requeue(rqm, "robot1", task)
        re_task = await rqm.get_queue("robot1").dequeue_by_aging()
        assert re_task.attempts == expected_attempts
        task = re_task


@pytest.mark.asyncio
async def test_requeue_at_limit_drops_task(caplog):
    """attempts 가 한도 직전(=MAX-1) 인 task 에 한 번 더 실패 → 큐에서 제거."""
    import logging

    rqm = RobotQueueManager()
    # 한도 직전 상태의 task 를 직접 인큐.
    pre_failure_task = QueuedTask(
        base_priority=10,
        enqueued_at=0.0,
        task_type="entry",
        record_id=99,
        attempts=MAX_DISPATCH_ATTEMPTS - 1,
    )
    await rqm._get_or_create("robot1").enqueue_existing(pre_failure_task)
    task = await rqm.get_queue("robot1").dequeue_by_aging()
    assert task.attempts == MAX_DISPATCH_ATTEMPTS - 1

    with caplog.at_level(logging.ERROR):
        await _requeue(rqm, "robot1", task)

    # 큐가 비어 있어야 한다.
    assert rqm.get_queue("robot1").size() == 0
    # ERROR 로그 한 줄 이상 남아야 한다.
    assert any("재시도 한도" in rec.message for rec in caplog.records)


@pytest.mark.asyncio
async def test_requeue_creates_queue_if_missing():
    """로봇 큐가 없는 희박 케이스도 안전하게 동작 (희박하지만 race condition 대비)."""
    rqm = RobotQueueManager()
    # 큐 미생성 상태에서 _requeue 호출.
    task = QueuedTask(
        base_priority=10,
        enqueued_at=0.0,
        task_type="entry",
        record_id=1,
        attempts=0,
    )
    await _requeue(rqm, "robot-new", task)
    queue = rqm.get_queue("robot-new")
    assert queue is not None
    assert queue.size() == 1
