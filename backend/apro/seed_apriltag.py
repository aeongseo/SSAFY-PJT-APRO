"""
apriltag 테이블 초기 데이터 삽입 스크립트.

test_viz.py 의 build_mock_graph() 와 동일한 좌표 공식을 사용해
실제 DB에 합성 좌표를 삽입한다.
실제 로봇 환경에서는 이 값을 실측 좌표로 교체해야 한다.

실행:
    python seed_apriltag.py
"""

from database import SessionLocal, init_db
from graph.builder import COL_GAP, PARKING_COLS, ROW_GAP
from models import init  # noqa: F401 — 모든 모델을 Base에 등록해 init_db()가 테이블을 생성하게 함
from sqlalchemy import text

C  = PARKING_COLS
cx = C * COL_GAP          # 통로 중간 노드 x (코리더 열)
zx = (C + 1) * COL_GAP   # 전용 구역 x (Entry / Standby / Exit 열)

# ── 노드 ID 범위 (builder.py 와 동일한 공식)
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


def _collect_rows() -> list[dict]:
    """삽입할 apriltag 레코드 목록을 반환한다."""
    rows: list[dict] = []

    def add_row(ids: list[int], y: float, zone: str) -> None:
        for i, nid in enumerate(ids):
            rows.append({"id": nid, "pos_x": i * COL_GAP, "pos_y": y, "zone": zone})

    # 슬롯 행 노드
    add_row(P1_IDS,     1 * ROW_GAP, "slot")
    add_row(AISLE1_IDS, 2 * ROW_GAP, "slot")
    add_row(P2_IDS,     3 * ROW_GAP, "slot")
    add_row(P3_IDS,     4 * ROW_GAP, "slot")
    add_row(AISLE2_IDS, 5 * ROW_GAP, "slot")
    add_row(P4_IDS,     6 * ROW_GAP, "slot")

    # 통로 중간 노드 (코리더 열, x=cx)
    for nid, y in [
        (CORR_1,   1 * ROW_GAP),
        (AISLE1_R, 2 * ROW_GAP),
        (CORR_3,   3 * ROW_GAP),
        (CORR_4,   4 * ROW_GAP),
        (AISLE2_R, 5 * ROW_GAP),
        (CORR_6,   6 * ROW_GAP),
    ]:
        rows.append({"id": nid, "pos_x": cx, "pos_y": y, "zone": "slot"})

    # 전용 구역 노드 (x=zx)
    rows.append({"id": ENTRY,       "pos_x": zx, "pos_y": 1 * ROW_GAP, "zone": "entry"})
    rows.append({"id": STANDBY_TOP, "pos_x": zx, "pos_y": 3 * ROW_GAP, "zone": "standby"})
    rows.append({"id": STANDBY_BOT, "pos_x": zx, "pos_y": 4 * ROW_GAP, "zone": "standby"})
    rows.append({"id": EXIT_NODE,   "pos_x": zx, "pos_y": 6 * ROW_GAP, "zone": "exit"})

    return rows


def seed() -> None:
    init_db()  # 테이블이 없으면 생성

    db = SessionLocal()
    try:
        existing = db.execute(text("SELECT COUNT(*) FROM apriltag")).scalar()
        if existing > 0:
            print(f"이미 {existing}개의 apriltag 데이터가 있습니다. 스킵합니다.")
            return

        rows = _collect_rows()
        db.execute(
            text("INSERT INTO apriltag (id, pos_x, pos_y, zone) VALUES (:id, :pos_x, :pos_y, :zone)"),
            rows,
        )
        db.commit()
        print(f"apriltag {len(rows)}개 삽입 완료 (PARKING_COLS={C})")
    finally:
        db.close()


if __name__ == "__main__":
    seed()
