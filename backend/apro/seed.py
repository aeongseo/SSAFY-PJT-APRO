"""
개발/테스트용 초기 데이터 삽입 스크립트.

아래 데이터를 순서대로 삽입한다:
  1. apriltag  — 주차장 노드 좌표 (test_viz.py 와 동일한 합성 좌표)
  2. robot     — 로봇 1대 (robot1)
  3. parking_slot — 주차 슬롯 28개 (P1~P4, 각 7칸)

실행:
    python seed.py

이미 데이터가 있는 테이블은 스킵한다.
실제 로봇 환경에서는 apriltag 좌표를 실측값으로 교체해야 한다.
"""

from database import SessionLocal, init_db
from graph.builder import COL_GAP, PARKING_COLS, ROW_GAP
from models import init  # noqa: F401 — 모든 모델을 Base에 등록
from sqlalchemy import text

C  = PARKING_COLS
cx = C * COL_GAP
zx = (C + 1) * COL_GAP

# ── 노드 ID 범위 (builder.py 와 동일)
P1_IDS      = list(range(1,         C + 1))
AISLE1_IDS  = list(range(C + 1,     2 * C + 1))
AISLE1_R    = 2 * C + 1
P2_IDS      = list(range(2 * C + 2, 3 * C + 2))
P3_IDS      = list(range(3 * C + 2, 4 * C + 2))
AISLE2_IDS  = list(range(4 * C + 2, 5 * C + 2))
AISLE2_R    = 5 * C + 2
P4_IDS      = list(range(5 * C + 3, 6 * C + 3))
ENTRY       = 6 * C + 3
STANDBY_TOP = 6 * C + 4
STANDBY_BOT = 6 * C + 5
EXIT_NODE   = 6 * C + 6
CORR_1      = 6 * C + 7
CORR_3      = 6 * C + 8
CORR_4      = 6 * C + 9
CORR_6      = 6 * C + 10


def _seed_apriltag(db) -> None:
    existing = db.execute(text("SELECT COUNT(*) FROM apriltag")).scalar()
    if existing > 0:
        print(f"  [SKIP] apriltag — 이미 {existing}개 존재")
        return

    rows: list[dict] = []

    def add_row(ids: list[int], y: float, zone: str) -> None:
        for i, nid in enumerate(ids):
            rows.append({"id": nid, "pos_x": i * COL_GAP, "pos_y": y, "zone": zone})

    add_row(P1_IDS,     1 * ROW_GAP, "slot")
    add_row(AISLE1_IDS, 2 * ROW_GAP, "slot")
    add_row(P2_IDS,     3 * ROW_GAP, "slot")
    add_row(P3_IDS,     4 * ROW_GAP, "slot")
    add_row(AISLE2_IDS, 5 * ROW_GAP, "slot")
    add_row(P4_IDS,     6 * ROW_GAP, "slot")

    for nid, y in [
        (CORR_1,   1 * ROW_GAP), (AISLE1_R, 2 * ROW_GAP),
        (CORR_3,   3 * ROW_GAP), (CORR_4,   4 * ROW_GAP),
        (AISLE2_R, 5 * ROW_GAP), (CORR_6,   6 * ROW_GAP),
    ]:
        rows.append({"id": nid, "pos_x": cx, "pos_y": y, "zone": "slot"})

    rows.append({"id": ENTRY,       "pos_x": zx, "pos_y": 1 * ROW_GAP, "zone": "entry"})
    rows.append({"id": STANDBY_TOP, "pos_x": zx, "pos_y": 3 * ROW_GAP, "zone": "standby"})
    rows.append({"id": STANDBY_BOT, "pos_x": zx, "pos_y": 4 * ROW_GAP, "zone": "standby"})
    rows.append({"id": EXIT_NODE,   "pos_x": zx, "pos_y": 6 * ROW_GAP, "zone": "exit"})

    db.execute(
        text("INSERT INTO apriltag (id, pos_x, pos_y, zone) VALUES (:id, :pos_x, :pos_y, :zone)"),
        rows,
    )
    print(f"  [OK]   apriltag — {len(rows)}개 삽입 (PARKING_COLS={C})")


def _seed_robots(db) -> None:
    existing = db.execute(text("SELECT COUNT(*) FROM robot")).scalar()
    if existing > 0:
        print(f"  [SKIP] robot — 이미 {existing}개 존재")
        return

    db.execute(
        text("INSERT INTO robot (robot_code, status) VALUES (:code, :status)"),
        [{"code": "robot1", "status": "idle"}],
    )
    print("  [OK]   robot — robot1 삽입")


def _seed_parking_slots(db) -> None:
    existing = db.execute(text("SELECT COUNT(*) FROM parking_slot")).scalar()
    if existing > 0:
        print(f"  [SKIP] parking_slot — 이미 {existing}개 존재")
        return

    # P1~P4 각 C칸, apriltag_id는 builder.py 의 슬롯 ID 범위와 일치
    slot_groups = [
        ("P1", P1_IDS),
        ("P2", P2_IDS),
        ("P3", P3_IDS),
        ("P4", P4_IDS),
    ]

    rows: list[dict] = []
    for group, ids in slot_groups:
        for i, apriltag_id in enumerate(ids, start=1):
            rows.append({
                "slot_code":   f"{group}-{i}",
                "apriltag_id": apriltag_id,
                "status":      "available",
            })

    db.execute(
        text("INSERT INTO parking_slot (slot_code, apriltag_id, status) "
             "VALUES (:slot_code, :apriltag_id, :status)"),
        rows,
    )
    print(f"  [OK]   parking_slot — {len(rows)}개 삽입")


def seed() -> None:
    print("=== 초기 데이터 삽입 시작 ===")
    init_db()

    db = SessionLocal()
    try:
        _seed_apriltag(db)
        _seed_robots(db)
        _seed_parking_slots(db)
        db.commit()
    finally:
        db.close()

    print("=== 완료 ===")


if __name__ == "__main__":
    seed()
