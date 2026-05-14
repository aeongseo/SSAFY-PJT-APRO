"""
개발/테스트용 초기 데이터 삽입 스크립트.

전체 API(입출차·슬롯·로봇·태스크·위치·긴급 로그)를 한 번에 검증할 수 있도록
모든 도메인 테이블에 최소 한 건 이상의 샘플 데이터를 삽입한다.

삽입 순서(외래키 의존):
  1. apriltag             — 주차장 노드 좌표
  2. robot                — 로봇 2대 (robot1 ↔ robot2 상호 페어)
  3. parking_slot         — 주차 슬롯 (P1~P4, 각 PARKING_COLS 칸)
  4. parking_record       — 입출차 기록 (unassigned/assigned/parked/retrieve_requested/retrieved)
  5. robot_task           — 로봇 태스크 (done/cancelled 이력 + 진행 중 없음)
  6. emergency_log        — 긴급 로그 (resolved 2건 + 미해결 2건)
  7. robot_location_log   — 로봇별 최신 위치 1건 (TimescaleDB hypertable)

실행:
    python seed.py

이미 데이터가 있는 테이블은 스킵한다.
실제 로봇 환경에서는 apriltag 좌표를 실측값으로 교체해야 한다.
"""

from datetime import datetime, timedelta, timezone

from database import SessionLocal, init_db
from graph.builder import (
    CX_ZX_GAP_M,
    P2_P3_GAP_M,
    PARKING_COLS,
    P_AISLE_GAP_M,
    SLOT_COL_GAP_M,
    SLOT_CX_GAP_M,
    STANDBY_ID,
    full_node_ids,
)
from models import init  # noqa: F401 — 모든 모델을 Base에 등록
from sqlalchemy import text

C = PARKING_COLS


# ── 시연맵(C=1) 시드 데이터 ────────────────────────────────────────────────────
# id 1~9 row-major, 좌표는 m 단위 실측값. builder._build_demo_edges 와 매핑 일치.
# 통로(aisle) 노드(id 2, 4, 5, 8) 는 zone=None — entry/slot/exit/standby 어디에도 속하지 않음.
# 풀맵(C=7) 의 우측 3×3 ID 와 동일 매핑 — 프론트가 시연 DB 데이터에 가짜 노드를 합쳐 풀맵 렌더링 시 일관됨.
DEMO_TAGS: list[tuple[int, float, float, str | None]] = [
    # (id, x, y, zone)
    (1, -1.575,  0.875, "slot"),     # slot1
    (2, -0.875,  0.875, None),
    (3,  0.0,    0.875, "entry"),
    (4, -1.575,  0.0,   None),
    (5, -0.875,  0.0,   None),
    (6,  0.0,    0.0,   "standby"),
    (7, -1.575, -0.875, "slot"),     # slot2
    (8, -0.875, -0.875, None),
    (9,  0.0,   -0.875, "exit"),
]
DEMO_STANDBY_POS: tuple[float, float] = (0.0, 0.0)
# 시연 슬롯: 풀맵의 우측 끝 슬롯(P1-7, P2-7) 과 동일한 slot_code 사용 → 대시보드 매핑 일관.
DEMO_SLOTS: list[tuple[str, int]] = [
    # (slot_code, apriltag_id)
    ("P1-7", 1),  # slot1
    ("P2-7", 7),  # slot2
]


# ── 1) apriltag ───────────────────────────────────────────────────────────────

def _seed_apriltag(db) -> None:
    """풀맵 51 노드 삽입 — m 단위 좌표, builder.full_node_ids 와 ID 체계 일치.

    원점(0,0) = standby (단일, Aisle1 행 zx 컬럼).
    통로 노드(Aisle1/Aisle2 행 전체 + cx 컬럼 전체) 는 zone=None.
    """
    existing = db.execute(text("SELECT COUNT(*) FROM apriltag")).scalar()
    if existing > 0:
        print(f"  [SKIP] apriltag — 이미 {existing}개 존재")
        return

    ids = full_node_ids(C)

    # x: 슬롯 컬럼 0..C-1, cx, zx
    x_cx = -CX_ZX_GAP_M
    x_zx = 0.0
    x_slot = [
        -(C - 1 - i) * SLOT_COL_GAP_M - SLOT_CX_GAP_M - CX_ZX_GAP_M
        for i in range(C)
    ]

    # y: 행별. Aisle1 = 0 (standby 기준).
    y_p1     = P_AISLE_GAP_M
    y_aisle1 = 0.0
    y_p2     = -P_AISLE_GAP_M
    y_p3     = y_p2 - P2_P3_GAP_M
    y_aisle2 = y_p3 - P_AISLE_GAP_M
    y_p4     = y_aisle2 - P_AISLE_GAP_M

    rows: list[dict] = []

    def append(nid: int, x: float, y: float, zone: str | None) -> None:
        rows.append({"id": nid, "pos_x": x, "pos_y": y, "zone": zone})

    # 슬롯 행 (P1/P2/P3/P4) — 슬롯 컬럼 노드 zone="slot"
    for i, nid in enumerate(ids["p1"]):  append(nid, x_slot[i], y_p1, "slot")
    for i, nid in enumerate(ids["p2"]):  append(nid, x_slot[i], y_p2, "slot")
    for i, nid in enumerate(ids["p3"]):  append(nid, x_slot[i], y_p3, "slot")
    for i, nid in enumerate(ids["p4"]):  append(nid, x_slot[i], y_p4, "slot")

    # 통로 행 (Aisle1/Aisle2) — 모든 노드 zone=None
    for i, nid in enumerate(ids["aisle1"]): append(nid, x_slot[i], y_aisle1, None)
    for i, nid in enumerate(ids["aisle2"]): append(nid, x_slot[i], y_aisle2, None)

    # cx 컬럼 통로 노드 — zone=None
    append(ids["corr_p1"],  x_cx, y_p1,     None)
    append(ids["aisle1_r"], x_cx, y_aisle1, None)
    append(ids["corr_p2"],  x_cx, y_p2,     None)
    append(ids["corr_p3"],  x_cx, y_p3,     None)
    append(ids["aisle2_r"], x_cx, y_aisle2, None)
    append(ids["corr_p4"],  x_cx, y_p4,     None)

    # zx 컬럼 — entry / standby / exit (단일 standby)
    append(ids["entry"],   x_zx, y_p1,     "entry")
    append(ids["standby"], x_zx, y_aisle1, "standby")
    append(ids["exit"],    x_zx, y_p2,     "exit")

    db.execute(
        text("INSERT INTO apriltag (id, pos_x, pos_y, zone) VALUES (:id, :pos_x, :pos_y, :zone)"),
        rows,
    )
    print(f"  [OK]   apriltag — {len(rows)}개 삽입 (PARKING_COLS={C})")


# ── 2) robot ──────────────────────────────────────────────────────────────────

def _seed_robots(db) -> None:
    """로봇 2대를 상호 페어로 삽입.

    Robot.pair_id 는 자기참조 FK 이며 UNIQUE 제약이 걸려 있어
    A↔B 가 서로를 가리키도록 두 번에 나눠 UPDATE 한다.
    """
    existing = db.execute(text("SELECT COUNT(*) FROM robot")).scalar()
    if existing > 0:
        print(f"  [SKIP] robot — 이미 {existing}개 존재")
        return

    # 2-1) 로봇 2대 INSERT. 둘 다 단일 standby(id 6) 에 초기 배치.
    db.execute(
        text(
            "INSERT INTO robot (robot_code, status, current_node_id) "
            "VALUES (:code, :status, :node)"
        ),
        [
            {"code": "robot1", "status": "idle", "node": STANDBY_ID},
            {"code": "robot2", "status": "idle", "node": STANDBY_ID},
        ],
    )

    # 2-2) 상호 페어 UPDATE. id 는 자동 채번이라 robot_code 로 찾아 묶는다.
    db.execute(
        text(
            "UPDATE robot SET pair_id = (SELECT id FROM robot WHERE robot_code = 'robot2') "
            "WHERE robot_code = 'robot1'"
        )
    )
    db.execute(
        text(
            "UPDATE robot SET pair_id = (SELECT id FROM robot WHERE robot_code = 'robot1') "
            "WHERE robot_code = 'robot2'"
        )
    )
    print("  [OK]   robot — robot1 ↔ robot2 페어로 삽입")


# ── 3) parking_slot ───────────────────────────────────────────────────────────

def _seed_parking_slots(db) -> None:
    existing = db.execute(text("SELECT COUNT(*) FROM parking_slot")).scalar()
    if existing > 0:
        print(f"  [SKIP] parking_slot — 이미 {existing}개 존재")
        return

    # P1~P4 각 C칸, apriltag_id는 builder.full_node_ids 의 슬롯 ID 와 일치
    node_ids = full_node_ids(C)
    slot_groups = [
        ("P1", node_ids["p1"]),
        ("P2", node_ids["p2"]),
        ("P3", node_ids["p3"]),
        ("P4", node_ids["p4"]),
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


# ── 4) parking_record ─────────────────────────────────────────────────────────

def _seed_parking_records(db) -> None:
    """주차 기록을 모든 parking_status 단계별로 1건씩 삽입.

    동시에 해당 슬롯의 상태도 일관되게 갱신한다:
      - assigned             → slot.status = reserved
      - parked               → slot.status = occupied
      - retrieve_requested   → slot.status = occupied (아직 빠지지 않음)
      - retrieved            → slot.status = available (이미 빠짐, exit_time 채움)
    """
    existing = db.execute(text("SELECT COUNT(*) FROM parking_record")).scalar()
    if existing > 0:
        print(f"  [SKIP] parking_record — 이미 {existing}개 존재")
        return

    # 슬롯 4개를 미리 확보 (P1-1 ~ P1-4 사용).
    slot_rows = db.execute(
        text(
            "SELECT id, slot_code FROM parking_slot "
            "WHERE slot_code IN ('P1-1','P1-2','P1-3','P1-4') "
            "ORDER BY slot_code"
        )
    ).fetchall()
    slot_by_code = {row.slot_code: row.id for row in slot_rows}

    now = datetime.now(timezone.utc)

    # 시간은 entry_time DESC 순으로 보이도록 약간씩 과거로 분산.
    records = [
        # (license_plate, slot_id, entry_offset_min, exit_offset_min, entry_status, parking_status)
        ("11가1111", None,                   -5,   None, "confirmed", "unassigned"),
        ("22나2222", slot_by_code["P1-1"],  -30,   None, "confirmed", "assigned"),
        ("33다3333", slot_by_code["P1-2"],  -60,   None, "confirmed", "parked"),
        ("44라4444", slot_by_code["P1-3"],  -90,   None, "confirmed", "retrieve_requested"),
        ("55마5555", slot_by_code["P1-4"], -180,    -10, "confirmed", "retrieved"),
        ("99허9999", None,                  -45,   None, "rejected",  "unassigned"),
    ]

    for plate, slot_id, entry_off, exit_off, entry_st, park_st in records:
        entry_time = now + timedelta(minutes=entry_off)
        exit_time = (now + timedelta(minutes=exit_off)) if exit_off is not None else None
        db.execute(
            text(
                "INSERT INTO parking_record "
                "(license_plate, slot_id, entry_time, exit_time, entry_status, parking_status) "
                "VALUES (:plate, :slot, :entry, :exit, :estatus, :pstatus)"
            ),
            {
                "plate": plate, "slot": slot_id,
                "entry": entry_time, "exit": exit_time,
                "estatus": entry_st, "pstatus": park_st,
            },
        )

    # 슬롯 상태 동기화.
    db.execute(text(
        "UPDATE parking_slot SET status = 'reserved' WHERE id = :sid"
    ), {"sid": slot_by_code["P1-1"]})
    db.execute(text(
        "UPDATE parking_slot SET status = 'occupied' WHERE id IN (:s1, :s2)"
    ), {"s1": slot_by_code["P1-2"], "s2": slot_by_code["P1-3"]})
    # P1-4 는 retrieved 이므로 available 그대로 둔다 (이미 기본값).

    print(f"  [OK]   parking_record — {len(records)}건 + 슬롯 상태 동기화")


# ── 5) robot_task ─────────────────────────────────────────────────────────────

def _seed_robot_tasks(db) -> None:
    """과거 태스크 이력 몇 건을 done/cancelled 로 삽입.

    in_progress 태스크는 만들지 않는다 — dispatcher 가 부팅 시 큐를 다시 채우는데
    인위적으로 in_progress 를 심으면 상태 일관성이 깨질 수 있다.
    """
    existing = db.execute(text("SELECT COUNT(*) FROM robot_task")).scalar()
    if existing > 0:
        print(f"  [SKIP] robot_task — 이미 {existing}개 존재")
        return

    robot_rows = db.execute(
        text("SELECT id, robot_code FROM robot ORDER BY id")
    ).fetchall()
    robot_by_code = {r.robot_code: r.id for r in robot_rows}

    record_rows = db.execute(
        text("SELECT id, license_plate FROM parking_record ORDER BY id")
    ).fetchall()
    record_by_plate = {r.license_plate: r.id for r in record_rows}

    now = datetime.now(timezone.utc)

    # 55마5555(retrieved) 의 입차/출차 흐름을 done 으로, 33다3333(parked) 의 입차 흐름을 done 으로.
    # 그리고 임의 cancelled 1건.
    tasks = [
        # (robot_code, record_plate, task_type, destination, seq, status, completed_offset_min)
        ("robot1", "55마5555", "move",  "entry",    1, "done",      -175),
        ("robot1", "55마5555", "lift",  None,       2, "done",      -170),
        ("robot1", "55마5555", "move",  "slot",     3, "done",      -160),
        ("robot1", "55마5555", "lower", None,       4, "done",      -155),
        ("robot1", "55마5555", "move",  "exit",     5, "done",       -20),
        ("robot2", "33다3333", "move",  "entry",    1, "done",       -55),
        ("robot2", "33다3333", "lift",  None,       2, "done",       -50),
        ("robot2", "33다3333", "move",  "slot",     3, "done",       -45),
        ("robot2", "33다3333", "lower", None,       4, "done",       -40),
        ("robot2", None,        "move",  "standby", 1, "cancelled", -10),
    ]

    for code, plate, ttype, dest, seq, status, off in tasks:
        completed_at = now + timedelta(minutes=off)
        # 시작은 완료 1분 전으로 단순화.
        started_at = completed_at - timedelta(minutes=1)
        db.execute(
            text(
                "INSERT INTO robot_task "
                "(robot_id, record_id, task_type, destination, seq, status, "
                " started_at, completed_at, order_update_id) "
                "VALUES (:rid, :recid, :ttype, :dest, :seq, :status, "
                ":started, :completed, 0)"
            ),
            {
                "rid": robot_by_code[code],
                "recid": record_by_plate.get(plate) if plate else None,
                "ttype": ttype, "dest": dest, "seq": seq, "status": status,
                "started": started_at, "completed": completed_at,
            },
        )

    print(f"  [OK]   robot_task — {len(tasks)}건 삽입 (done/cancelled)")


# ── 6) emergency_log ──────────────────────────────────────────────────────────

def _seed_emergency_logs(db) -> None:
    """긴급 로그를 resolved 2건 + 미해결 2건으로 삽입.

    GET /emergency-logs 의 resolved 필터와 PATCH 의 200/409 케이스를
    동시에 검증할 수 있도록 두 부류를 모두 둔다.
    """
    existing = db.execute(text("SELECT COUNT(*) FROM emergency_log")).scalar()
    if existing > 0:
        print(f"  [SKIP] emergency_log — 이미 {existing}개 존재")
        return

    robot_rows = db.execute(
        text("SELECT id, robot_code FROM robot ORDER BY id")
    ).fetchall()
    robot_by_code = {r.robot_code: r.id for r in robot_rows}

    now = datetime.now(timezone.utc)

    # (robot_code, reason, occurred_offset_min, resolved_offset_min or None, description)
    logs = [
        ("robot1", "apriltag_timeout", -120, -110, "AprilTag 인식 타임아웃 — 자동 복구"),
        ("robot2", "sensor_error",     -200, -195, "라이다 일시 오류 — 자동 복구"),
        ("robot1", "manual_stop",       -15, None, "운영자 수동 E-stop (미복구)"),
        ("robot2", "path_deviation",     -8, None, "경로 이탈 감지 (미복구)"),
    ]

    for code, reason, occ_off, res_off, desc in logs:
        occurred_at = now + timedelta(minutes=occ_off)
        resolved_at = (now + timedelta(minutes=res_off)) if res_off is not None else None
        db.execute(
            text(
                "INSERT INTO emergency_log "
                "(robot_id, task_id, reason, description, occurred_at, resolved_at) "
                "VALUES (:rid, NULL, :reason, :desc, :occ, :res)"
            ),
            {
                "rid": robot_by_code[code], "reason": reason,
                "desc": desc, "occ": occurred_at, "res": resolved_at,
            },
        )

    print(f"  [OK]   emergency_log — {len(logs)}건 삽입 (resolved 2 / 미해결 2)")


# ── 7) robot_location_log ─────────────────────────────────────────────────────

def _seed_robot_location_logs(db) -> None:
    """로봇별 최신 위치 1건씩 삽입.

    GET /robots/{id}/location/latest 와 GET /robots/{id} 응답의 last_location
    필드를 즉시 검증할 수 있도록 standby 노드 좌표를 기준으로 채워 둔다.
    robot_location_log 는 TimescaleDB hypertable 이라 (time, robot_id) 복합 PK 다.
    """
    existing = db.execute(text("SELECT COUNT(*) FROM robot_location_log")).scalar()
    if existing > 0:
        print(f"  [SKIP] robot_location_log — 이미 {existing}개 존재")
        return

    now = datetime.now(timezone.utc)

    rows = [
        # 두 로봇 모두 단일 standby(0, 0) 좌표
        {"code": "robot1", "x": 0.0, "y": 0.0, "h": 0.0,
         "time": now - timedelta(seconds=5)},
        {"code": "robot2", "x": 0.0, "y": 0.0, "h": 0.0,
         "time": now - timedelta(seconds=5)},
    ]

    for row in rows:
        db.execute(
            text(
                "INSERT INTO robot_location_log (time, robot_id, pos_x, pos_y, heading) "
                "VALUES (:time, "
                "        (SELECT id FROM robot WHERE robot_code = :code), "
                "        :x, :y, :h)"
            ),
            row,
        )

    print(f"  [OK]   robot_location_log — {len(rows)}건 삽입")


# ══════════════════════════════════════════════════════════════════════════════
# 시연맵(C=1) 전용 시드 — 풀맵과 노드 ID 체계가 달라 별도 함수로 분리한다.
# 두 슬롯(slot1=id 1, slot2=id 7)만 존재하므로 records/tasks 도 축소 구성한다.
# ══════════════════════════════════════════════════════════════════════════════

def _seed_demo_apriltag(db) -> None:
    existing = db.execute(text("SELECT COUNT(*) FROM apriltag")).scalar()
    if existing > 0:
        print(f"  [SKIP] apriltag — 이미 {existing}개 존재")
        return

    rows = [
        {"id": nid, "pos_x": x, "pos_y": y, "zone": zone}
        for nid, x, y, zone in DEMO_TAGS
    ]
    db.execute(
        text("INSERT INTO apriltag (id, pos_x, pos_y, zone) VALUES (:id, :pos_x, :pos_y, :zone)"),
        rows,
    )
    print(f"  [OK]   apriltag — {len(rows)}개 삽입 (시연맵 C=1)")


def _seed_demo_robots(db) -> None:
    """시연: 로봇 2대 모두 단일 standby(id 6) 에 배치."""
    existing = db.execute(text("SELECT COUNT(*) FROM robot")).scalar()
    if existing > 0:
        print(f"  [SKIP] robot — 이미 {existing}개 존재")
        return

    db.execute(
        text(
            "INSERT INTO robot (robot_code, status, current_node_id) "
            "VALUES (:code, :status, :node)"
        ),
        [
            {"code": "robot1", "status": "idle", "node": DEMO_STANDBY_ID},
            {"code": "robot2", "status": "idle", "node": DEMO_STANDBY_ID},
        ],
    )
    db.execute(text(
        "UPDATE robot SET pair_id = (SELECT id FROM robot WHERE robot_code = 'robot2') "
        "WHERE robot_code = 'robot1'"
    ))
    db.execute(text(
        "UPDATE robot SET pair_id = (SELECT id FROM robot WHERE robot_code = 'robot1') "
        "WHERE robot_code = 'robot2'"
    ))
    print("  [OK]   robot — robot1 ↔ robot2 페어로 삽입 (둘 다 standby)")


def _seed_demo_parking_slots(db) -> None:
    existing = db.execute(text("SELECT COUNT(*) FROM parking_slot")).scalar()
    if existing > 0:
        print(f"  [SKIP] parking_slot — 이미 {existing}개 존재")
        return

    rows = [
        {"slot_code": code, "apriltag_id": tag_id, "status": "available"}
        for code, tag_id in DEMO_SLOTS
    ]
    db.execute(
        text("INSERT INTO parking_slot (slot_code, apriltag_id, status) "
             "VALUES (:slot_code, :apriltag_id, :status)"),
        rows,
    )
    print(f"  [OK]   parking_slot — {len(rows)}개 삽입 (slot1, slot2)")


def _seed_demo_parking_records(db) -> None:
    """시연 슬롯 2개에 맞춰 5건 시드.

    P1-7 ← retrieved(과거) → assigned(현재)  → 최종 status = reserved
    P2-7 ← parked(현재)                       → 최종 status = occupied
    retrieve_requested 상태는 슬롯 부족으로 시연에서 생략.
    """
    existing = db.execute(text("SELECT COUNT(*) FROM parking_record")).scalar()
    if existing > 0:
        print(f"  [SKIP] parking_record — 이미 {existing}개 존재")
        return

    slot_rows = db.execute(
        text("SELECT id, slot_code FROM parking_slot "
             "WHERE slot_code IN ('P1-7','P2-7') ORDER BY slot_code")
    ).fetchall()
    slot_by_code = {r.slot_code: r.id for r in slot_rows}

    now = datetime.now(timezone.utc)
    records = [
        # (plate, slot_code, entry_offset_min, exit_offset_min, entry_status, parking_status)
        ("11가1111", None,   -5,   None, "confirmed", "unassigned"),
        ("22나2222", "P1-7", -30,  None, "confirmed", "assigned"),
        ("33다3333", "P2-7", -60,  None, "confirmed", "parked"),
        ("55마5555", "P1-7", -180, -10,  "confirmed", "retrieved"),
        ("99허9999", None,   -45,  None, "rejected",  "unassigned"),
    ]

    for plate, slot_code, entry_off, exit_off, entry_st, park_st in records:
        entry_time = now + timedelta(minutes=entry_off)
        exit_time = (now + timedelta(minutes=exit_off)) if exit_off is not None else None
        db.execute(
            text(
                "INSERT INTO parking_record "
                "(license_plate, slot_id, entry_time, exit_time, entry_status, parking_status) "
                "VALUES (:plate, :slot, :entry, :exit, :estatus, :pstatus)"
            ),
            {
                "plate": plate,
                "slot": slot_by_code[slot_code] if slot_code else None,
                "entry": entry_time, "exit": exit_time,
                "estatus": entry_st, "pstatus": park_st,
            },
        )

    # 슬롯 상태 동기화: P1-7=reserved (현재 assigned), P2-7=occupied (현재 parked)
    db.execute(text("UPDATE parking_slot SET status = 'reserved' WHERE id = :sid"),
               {"sid": slot_by_code["P1-7"]})
    db.execute(text("UPDATE parking_slot SET status = 'occupied' WHERE id = :sid"),
               {"sid": slot_by_code["P2-7"]})

    print(f"  [OK]   parking_record — {len(records)}건 + 슬롯 상태 동기화")


def _seed_demo_robot_tasks(db) -> None:
    """시연: 55마5555 retrieval flow(5) + 33다3333 entry flow(4) + cancelled 1건."""
    existing = db.execute(text("SELECT COUNT(*) FROM robot_task")).scalar()
    if existing > 0:
        print(f"  [SKIP] robot_task — 이미 {existing}개 존재")
        return

    robot_rows = db.execute(text("SELECT id, robot_code FROM robot ORDER BY id")).fetchall()
    robot_by_code = {r.robot_code: r.id for r in robot_rows}
    record_rows = db.execute(text("SELECT id, license_plate FROM parking_record ORDER BY id")).fetchall()
    record_by_plate = {r.license_plate: r.id for r in record_rows}

    now = datetime.now(timezone.utc)
    tasks = [
        ("robot1", "55마5555", "move",  "entry",    1, "done",      -175),
        ("robot1", "55마5555", "lift",  None,       2, "done",      -170),
        ("robot1", "55마5555", "move",  "slot",     3, "done",      -160),
        ("robot1", "55마5555", "lower", None,       4, "done",      -155),
        ("robot1", "55마5555", "move",  "exit",     5, "done",       -20),
        ("robot2", "33다3333", "move",  "entry",    1, "done",       -55),
        ("robot2", "33다3333", "lift",  None,       2, "done",       -50),
        ("robot2", "33다3333", "move",  "slot",     3, "done",       -45),
        ("robot2", "33다3333", "lower", None,       4, "done",       -40),
        ("robot2", None,        "move", "standby",  1, "cancelled",  -10),
    ]

    for code, plate, ttype, dest, seq, status, off in tasks:
        completed_at = now + timedelta(minutes=off)
        started_at = completed_at - timedelta(minutes=1)
        db.execute(
            text(
                "INSERT INTO robot_task "
                "(robot_id, record_id, task_type, destination, seq, status, "
                " started_at, completed_at, order_update_id) "
                "VALUES (:rid, :recid, :ttype, :dest, :seq, :status, "
                ":started, :completed, 0)"
            ),
            {
                "rid": robot_by_code[code],
                "recid": record_by_plate.get(plate) if plate else None,
                "ttype": ttype, "dest": dest, "seq": seq, "status": status,
                "started": started_at, "completed": completed_at,
            },
        )

    print(f"  [OK]   robot_task — {len(tasks)}건 삽입 (done/cancelled)")


def _seed_demo_emergency_logs(db) -> None:
    """시연: 풀맵과 동일 (슬롯/노드 의존 없음)."""
    existing = db.execute(text("SELECT COUNT(*) FROM emergency_log")).scalar()
    if existing > 0:
        print(f"  [SKIP] emergency_log — 이미 {existing}개 존재")
        return

    robot_rows = db.execute(text("SELECT id, robot_code FROM robot ORDER BY id")).fetchall()
    robot_by_code = {r.robot_code: r.id for r in robot_rows}

    now = datetime.now(timezone.utc)
    logs = [
        ("robot1", "apriltag_timeout", -120, -110, "AprilTag 인식 타임아웃 — 자동 복구"),
        ("robot2", "sensor_error",     -200, -195, "라이다 일시 오류 — 자동 복구"),
        ("robot1", "manual_stop",       -15, None, "운영자 수동 E-stop (미복구)"),
        ("robot2", "path_deviation",     -8, None, "경로 이탈 감지 (미복구)"),
    ]

    for code, reason, occ_off, res_off, desc in logs:
        occurred_at = now + timedelta(minutes=occ_off)
        resolved_at = (now + timedelta(minutes=res_off)) if res_off is not None else None
        db.execute(
            text(
                "INSERT INTO emergency_log "
                "(robot_id, task_id, reason, description, occurred_at, resolved_at) "
                "VALUES (:rid, NULL, :reason, :desc, :occ, :res)"
            ),
            {
                "rid": robot_by_code[code], "reason": reason,
                "desc": desc, "occ": occurred_at, "res": resolved_at,
            },
        )

    print(f"  [OK]   emergency_log — {len(logs)}건 삽입 (resolved 2 / 미해결 2)")


def _seed_demo_robot_location_logs(db) -> None:
    """시연: 두 로봇 모두 standby 좌표 (0, 0) 로 초기 배치."""
    existing = db.execute(text("SELECT COUNT(*) FROM robot_location_log")).scalar()
    if existing > 0:
        print(f"  [SKIP] robot_location_log — 이미 {existing}개 존재")
        return

    now = datetime.now(timezone.utc)
    sx, sy = DEMO_STANDBY_POS
    rows = [
        {"code": "robot1", "x": sx, "y": sy, "h": 0.0,
         "time": now - timedelta(seconds=5)},
        {"code": "robot2", "x": sx, "y": sy, "h": 0.0,
         "time": now - timedelta(seconds=5)},
    ]
    for row in rows:
        db.execute(
            text(
                "INSERT INTO robot_location_log (time, robot_id, pos_x, pos_y, heading) "
                "VALUES (:time, "
                "        (SELECT id FROM robot WHERE robot_code = :code), "
                "        :x, :y, :h)"
            ),
            row,
        )

    print(f"  [OK]   robot_location_log — {len(rows)}건 삽입")


# ── entrypoint ────────────────────────────────────────────────────────────────

def seed() -> None:
    print(f"=== 초기 데이터 삽입 시작 (PARKING_COLS={C}) ===")
    init_db()

    db = SessionLocal()
    try:
        if C == 1:
            _seed_demo_apriltag(db)
            _seed_demo_robots(db)
            _seed_demo_parking_slots(db)
            _seed_demo_parking_records(db)
            _seed_demo_robot_tasks(db)
            _seed_demo_emergency_logs(db)
            _seed_demo_robot_location_logs(db)
        else:
            _seed_apriltag(db)
            _seed_robots(db)
            _seed_parking_slots(db)
            _seed_parking_records(db)
            _seed_robot_tasks(db)
            _seed_emergency_logs(db)
            _seed_robot_location_logs(db)
        db.commit()
    finally:
        db.close()

    print("=== 완료 ===")


if __name__ == "__main__":
    seed()
