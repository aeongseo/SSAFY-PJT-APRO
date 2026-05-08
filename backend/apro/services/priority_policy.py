"""
주차 태스크 우선순위 정책 — Aging 기법.

기본 우선순위 (낮은 숫자 = 높은 우선순위):
  출차(exit)  = 0   (최우선)
  입차(entry) = 10  (차선)

Aging:
  큐 대기 시간이 길어질수록 effective_priority가 감소해 앞으로 당겨진다.
  effective_priority = base_priority - (대기시간(초) / AGING_RATE)

  값이 낮을수록 먼저 처리된다 (min-heap 방식).

  AGING_RATE = 30  →  30초마다 우선순위 1씩 감소
  예) 입차 요청이 300초(5분) 대기하면 effective_priority = 10 - 10 = 0
      → 새로 들어온 출차 요청(=0)과 동등해져 기아 방지
"""

import time

# ── 기본 우선순위 상수 ─────────────────────────────────────────────────────────
BASE_PRIORITY_EXIT  = 0    # 출차: 최우선
BASE_PRIORITY_ENTRY = 10   # 입차: 차선

# ── Aging 설정 ────────────────────────────────────────────────────────────────
AGING_RATE = 30.0   # 이 시간(초)마다 우선순위 1씩 감소


def effective_priority(base_priority: int, enqueued_at: float) -> float:
    """
    현재 시각 기준으로 aging이 적용된 실효 우선순위를 반환한다.
    반환값이 낮을수록 먼저 처리된다.
    """
    waited_seconds = time.time() - enqueued_at
    return base_priority - (waited_seconds / AGING_RATE)
