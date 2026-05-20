"""
개발/테스트용 초기 데이터 삽입 스크립트.

전체 API(입출차·슬롯·로봇·태스크·위치·긴급 로그)를 한 번에 검증할 수 있도록
모든 도메인 테이블에 최소 한 건 이상의 샘플 데이터를 삽입한다.

삽입 순서(외래키 의존):
  1. apriltag             — 주차장 노드 좌표
  2. robot                — 로봇 2대 (robot1 ↔ robot2 상호 페어)
  3. parking_slot         — 주차 슬롯 (P1~P4, 각 PARKING_COLS 칸)
  4. parking_record       — 한달치 입출차 기록(시간대별 분포) + 현재 점유 상태
                           (apriltag 1/7/15/26/27/33 노드 슬롯만 parked, 그 외 모두 available)
  5. robot_task           — parking_record 와 연동된 done 태스크 + cancelled 1건
  6. emergency_log        — 한달치 긴급 로그 (전부 resolved)
  7. robot_location_log   — 로봇별 최신 위치 1건 (TimescaleDB hypertable)

실행:
    python seed.py

이미 데이터가 있는 테이블은 스킵한다.
실제 로봇 환경에서는 apriltag 좌표를 실측값으로 교체해야 한다.
"""

import logging
import random
from datetime import datetime, timedelta, timezone

logger = logging.getLogger(__name__)

from database import SessionLocal, init_db
from graph.builder import (
    PARKING_COLS,
    STANDBY_ID,
    build_node_specs,
    full_node_ids,
)
from models import init  # noqa: F401 — 모든 모델을 Base에 등록
from sqlalchemy import text

C = PARKING_COLS


# ── 시연맵(C=1) 시드 데이터 ────────────────────────────────────────────────────
DEMO_STANDBY_POS: tuple[float, float] = (0.0, 0.0)
# 시연 슬롯: 풀맵의 우측 끝 슬롯(P1-7, P2-7) 과 동일한 slot_code 사용 → 대시보드 매핑 일관.
DEMO_SLOTS: list[tuple[str, int]] = [
    # (slot_code, apriltag_id)
    ("P1-7", 1),  # slot1
    ("P2-7", 7),  # slot2
]


# ── 1) apriltag ───────────────────────────────────────────────────────────────

def _seed_apriltag(db) -> None:
    """풀맵 51 노드 삽입 — m 단위 좌표는 builder.build_node_specs 에서 가져온다."""
    existing = db.execute(text("SELECT COUNT(*) FROM apriltag")).scalar()
    if existing > 0:
        logger.info(f"  [SKIP] apriltag — 이미 {existing}개 존재")
        return

    rows = [
        {"id": nid, "pos_x": x, "pos_y": y, "zone": zone}
        for nid, x, y, zone in build_node_specs(C)
    ]
    db.execute(
        text("INSERT INTO apriltag (id, pos_x, pos_y, zone) VALUES (:id, :pos_x, :pos_y, :zone)"),
        rows,
    )
    logger.info(f"  [OK]   apriltag — {len(rows)}개 삽입 (PARKING_COLS={C})")


# ── 2) robot ──────────────────────────────────────────────────────────────────

def _seed_robots(db) -> None:
    """로봇 2대를 상호 페어로 삽입.

    Robot.pair_id 는 자기참조 FK 이며 UNIQUE 제약이 걸려 있어
    A↔B 가 서로를 가리키도록 두 번에 나눠 UPDATE 한다.
    """
    existing = db.execute(text("SELECT COUNT(*) FROM robot")).scalar()
    if existing > 0:
        logger.info(f"  [SKIP] robot — 이미 {existing}개 존재")
        return

    # 2-1) 로봇 2대 INSERT. 둘 다 단일 standby(id 6) 에 초기 배치.
    #     robot1 = leader, robot2 = follower. 마이그레이션 백필 정책
    #     ("id 작은 쪽이 leader") 과 일치하도록 명시한다.
    db.execute(
        text(
            "INSERT INTO robot (robot_code, status, current_node_id, robot_role) "
            "VALUES (:code, :status, :node, :role)"
        ),
        [
            {"code": "robot1", "status": "idle", "node": STANDBY_ID, "role": "leader"},
            {"code": "robot2", "status": "idle", "node": STANDBY_ID, "role": "follower"},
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
    logger.info("  [OK]   robot — robot1(leader) ↔ robot2(follower) 페어로 삽입")


# ── 3) parking_slot ───────────────────────────────────────────────────────────

def _seed_parking_slots(db) -> None:
    existing = db.execute(text("SELECT COUNT(*) FROM parking_slot")).scalar()
    if existing > 0:
        logger.info(f"  [SKIP] parking_slot — 이미 {existing}개 존재")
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
    logger.info(f"  [OK]   parking_slot — {len(rows)}개 삽입")


# ── 4) parking_record ─────────────────────────────────────────────────────────

# 현재 점유 중이어야 할 슬롯 (apriltag node id 기준) — 그 외는 모두 available.
OCCUPIED_SLOT_NODE_IDS: set[int] = {
    # P1: 11→P1-2, 12→P1-3, 13→P1-4, 15→P1-6, 1→P1-7
    11, 12, 13, 15, 1,
    # P2: 22→P2-1, 24→P2-3, 27→P2-6, 7→P2-7
    22, 24, 27, 7,
    # P3: 28→P3-1, 32→P3-5, 34→P3-7
    28, 32, 34,
    # P4: 43→P4-2, 45→P4-4, 46→P4-5, 47→P4-6, 48→P4-7
    43, 45, 46, 47, 48,
}

# 시간대별 입차 가중치 (0~23시). 출근(8~10) / 퇴근(18~20) 피크,
# 새벽 한산. 시간대별 입출차 분포 그래프를 그릴 때 의미 있는 패턴이 나오도록 설계.
HOUR_WEIGHTS: list[int] = [
    1, 1, 1, 1, 1, 2,        # 00~05
    3, 6, 12, 14, 10, 8,     # 06~11
    7, 6, 5, 5, 6, 9,        # 12~17
    13, 14, 11, 7, 4, 2,     # 18~23
]

PLATE_CONSONANTS = "가나다라마바사아자차카타파하허호"


def _make_plate(rng: random.Random, n: int) -> str:
    # 한국 번호판 양식 흉내 — 시드 데이터 식별용. UNIQUE 제약 없음.
    return f"{rng.randint(10, 99):02d}{rng.choice(PLATE_CONSONANTS)}{n % 10000:04d}"


def _seed_parking_records(db) -> None:
    """한달치 주차기록 + 현재 점유 상태 일괄 시드.

    설계:
      - 과거 30일간 retrieved 기록을 시간대 가중치(HOUR_WEIGHTS)에 따라 분산 생성.
        시간대별 입출차 분포 / 슬롯별 사용 빈도 차트를 의미 있게 만들기 위함.
      - 현재 점유 슬롯: EMPTY_SLOT_NODE_IDS(14, 29, 47) 를 제외한 모든 슬롯에
        parked 기록 1건씩 — entry_time 은 최근 1~7일 사이.
      - 거부된 입차(rejected) 몇 건을 섞어 GET /parking-records 의 필터링 검증.
      - assigned / retrieve_requested / unassigned 등 진행중 상태는 dispatcher 와
        상태 일관성 문제를 만들 수 있어 시드 단계에서는 만들지 않는다.
    """
    existing = db.execute(text("SELECT COUNT(*) FROM parking_record")).scalar()
    if existing > 0:
        logger.info(f"  [SKIP] parking_record — 이미 {existing}개 존재")
        return

    slot_rows = db.execute(
        text("SELECT id, slot_code, apriltag_id FROM parking_slot ORDER BY id")
    ).fetchall()
    if not slot_rows:
        logger.warning("  [SKIP] parking_record — parking_slot 비어 있음")
        return

    occupied_slots = [s for s in slot_rows if s.apriltag_id in OCCUPIED_SLOT_NODE_IDS]

    rng = random.Random(20260520)  # 재실행 결정성
    now = datetime.now(timezone.utc)
    plate_counter = 0

    rows: list[dict] = []

    # 1) 과거 30일치 retrieved 기록 — 일별 15~35건.
    for day_back in range(30, 0, -1):
        for _ in range(rng.randint(15, 35)):
            hour = rng.choices(range(24), weights=HOUR_WEIGHTS, k=1)[0]
            entry_time = (now - timedelta(days=day_back)).replace(
                hour=hour,
                minute=rng.randint(0, 59),
                second=rng.randint(0, 59),
                microsecond=0,
            )
            # 체류 20분 ~ 8시간 — 짧은 방문 / 장기 주차 모두 포함.
            duration = timedelta(minutes=rng.randint(20, 480))
            exit_time = entry_time + duration
            if exit_time >= now - timedelta(minutes=10):
                # 출차가 너무 최근이면 현재 점유와 헷갈리므로 잘라낸다.
                exit_time = now - timedelta(minutes=rng.randint(10, 60))
                if exit_time <= entry_time:
                    continue
            slot = rng.choice(slot_rows)  # 과거에는 EMPTY 슬롯도 사용된 적 있음
            plate_counter += 1
            rows.append({
                "plate": _make_plate(rng, plate_counter),
                "slot": slot.id,
                "entry": entry_time,
                "exit": exit_time,
                "estatus": "confirmed",
                "pstatus": "retrieved",
            })

    # 2) 현재 점유 — OCCUPIED 노드에 해당하는 슬롯에만 parked 1건.
    for slot in occupied_slots:
        days_ago = rng.randint(0, 6)
        hour = rng.choices(range(24), weights=HOUR_WEIGHTS, k=1)[0]
        entry_time = (now - timedelta(days=days_ago)).replace(
            hour=hour,
            minute=rng.randint(0, 59),
            second=rng.randint(0, 59),
            microsecond=0,
        )
        if entry_time > now - timedelta(minutes=15):
            entry_time = now - timedelta(hours=rng.randint(1, 24))
        plate_counter += 1
        rows.append({
            "plate": _make_plate(rng, plate_counter),
            "slot": slot.id,
            "entry": entry_time,
            "exit": None,
            "estatus": "confirmed",
            "pstatus": "parked",
        })

    # 3) 거부된 입차 — 슬롯 없음.
    for _ in range(6):
        day_back = rng.randint(0, 29)
        hour = rng.choices(range(24), weights=HOUR_WEIGHTS, k=1)[0]
        entry_time = (now - timedelta(days=day_back)).replace(
            hour=hour, minute=rng.randint(0, 59), second=0, microsecond=0,
        )
        plate_counter += 1
        rows.append({
            "plate": _make_plate(rng, plate_counter),
            "slot": None,
            "entry": entry_time,
            "exit": None,
            "estatus": "rejected",
            "pstatus": "unassigned",
        })

    db.execute(
        text(
            "INSERT INTO parking_record "
            "(license_plate, slot_id, entry_time, exit_time, entry_status, parking_status) "
            "VALUES (:plate, :slot, :entry, :exit, :estatus, :pstatus)"
        ),
        rows,
    )

    # 슬롯 상태 동기화 — OCCUPIED_SLOT_NODE_IDS 만 occupied, 나머지는 available 유지.
    from sqlalchemy import bindparam
    db.execute(
        text(
            "UPDATE parking_slot SET status = 'occupied' "
            "WHERE apriltag_id IN :nodes"
        ).bindparams(bindparam("nodes", expanding=True)),
        {"nodes": list(OCCUPIED_SLOT_NODE_IDS)},
    )

    parked = sum(1 for r in rows if r["pstatus"] == "parked")
    retrieved = sum(1 for r in rows if r["pstatus"] == "retrieved")
    rejected = sum(1 for r in rows if r["estatus"] == "rejected")
    logger.info(
        f"  [OK]   parking_record — {len(rows)}건 삽입 "
        f"(parked={parked}, retrieved={retrieved}, rejected={rejected}) "
        f"+ 슬롯 상태 동기화 (occupied={len(occupied_slots)}, available={len(slot_rows) - len(occupied_slots)})"
    )


# ── 5) robot_task ─────────────────────────────────────────────────────────────

def _seed_robot_tasks(db) -> None:
    """parking_record 시드와 연동된 done 태스크를 일괄 삽입.

    - 최근 retrieved 기록(최대 30건)에 대해 입차 4태스크 + 출차 5태스크 = 9건 생성
    - 현재 parked 기록 모두에 대해 입차 4태스크 생성
    - 운영 중 취소 1건(cancelled) 으로 상태 다양성 확보

    in_progress 는 만들지 않는다 — dispatcher 가 부팅 시 큐를 다시 채우는데
    인위적으로 in_progress 를 심으면 상태 일관성이 깨질 수 있다.
    """
    existing = db.execute(text("SELECT COUNT(*) FROM robot_task")).scalar()
    if existing > 0:
        logger.info(f"  [SKIP] robot_task — 이미 {existing}개 존재")
        return

    robot_rows = db.execute(text("SELECT id, robot_code FROM robot ORDER BY id")).fetchall()
    robot_by_code = {r.robot_code: r.id for r in robot_rows}

    # 입차 흐름이 있는 기록만 (rejected/unassigned 제외).
    recent_retrieved = db.execute(text(
        "SELECT id, entry_time, exit_time FROM parking_record "
        "WHERE parking_status = 'retrieved' AND slot_id IS NOT NULL "
        "ORDER BY exit_time DESC LIMIT 30"
    )).fetchall()
    parked_records = db.execute(text(
        "SELECT id, entry_time FROM parking_record "
        "WHERE parking_status = 'parked'"
    )).fetchall()

    rng = random.Random(20260521)
    now = datetime.now(timezone.utc)
    rows: list[dict] = []

    def push(rid: int, recid: int | None, ttype: str, dest: str | None,
             seq: int, status: str, started: datetime, completed: datetime) -> None:
        rows.append({
            "rid": rid, "recid": recid, "ttype": ttype, "dest": dest,
            "seq": seq, "status": status, "started": started, "completed": completed,
        })

    # (record_id, seq) UNIQUE 제약(이슈 251) 때문에 한 record 내에서 seq 가 유일해야 한다.
    # 따라서 입차/출차를 같은 record 에 모두 만들 때는 seq 를 이어붙인다.
    ENTRY_STEPS = [
        ("move",  "entry", 60),
        ("lift",  None,    20),
        ("move",  "slot",  90),
        ("lower", None,    20),
    ]
    RETRIEVAL_STEPS = [
        ("move",  "slot",    80),
        ("lift",  None,      20),
        ("move",  "exit",    70),
        ("lower", None,      20),
        ("move",  "standby", 60),
    ]

    def emit_flow(rec_id: int, anchor_time: datetime, steps: list, seq_start: int) -> None:
        rid = robot_by_code[rng.choice(["robot1", "robot2"])]
        t = anchor_time
        for offset, (ttype, dest, dur) in enumerate(steps):
            started = t
            completed = t + timedelta(seconds=dur)
            push(rid, rec_id, ttype, dest, seq_start + offset, "done", started, completed)
            t = completed

    for r in recent_retrieved:
        emit_flow(r.id, r.entry_time, ENTRY_STEPS, seq_start=1)
        # 출차는 exit_time 직전에 묶음 완료되도록 anchor 를 역산.
        retrieval_total = sum(s[2] for s in RETRIEVAL_STEPS)
        emit_flow(r.id, r.exit_time - timedelta(seconds=retrieval_total),
                  RETRIEVAL_STEPS, seq_start=len(ENTRY_STEPS) + 1)

    for r in parked_records:
        emit_flow(r.id, r.entry_time, ENTRY_STEPS, seq_start=1)

    # 취소된 standby 복귀 1건 — record 무관.
    cancelled_completed = now - timedelta(minutes=12)
    push(
        robot_by_code["robot2"], None, "move", "standby",
        1, "cancelled",
        cancelled_completed - timedelta(seconds=30),
        cancelled_completed,
    )

    # order_update_id 는 디스패처가 관리하지만 시드에서는 단순 증가값.
    for i, row in enumerate(rows):
        row["ouid"] = i

    db.execute(
        text(
            "INSERT INTO robot_task "
            "(robot_id, record_id, task_type, destination, seq, status, "
            " started_at, completed_at, order_update_id) "
            "VALUES (:rid, :recid, :ttype, :dest, :seq, :status, "
            ":started, :completed, :ouid)"
        ),
        rows,
    )

    logger.info(
        f"  [OK]   robot_task — {len(rows)}건 삽입 "
        f"(retrieved flow={len(recent_retrieved)}, parked entry={len(parked_records)}, cancelled=1)"
    )


# ── 6) emergency_log ──────────────────────────────────────────────────────────

def _seed_emergency_logs(db) -> None:
    """과거 한달치 긴급 로그를 모두 '해결' 상태로 삽입.

    미해결(resolved_at IS NULL) 로그는 시뮬레이션 부팅 직후 운영 알람을 띄우게 되어
    데모/시연 환경에서 노이즈가 된다. 시연용 시드에서는 해결 건만 채워 둔다.
    """
    existing = db.execute(text("SELECT COUNT(*) FROM emergency_log")).scalar()
    if existing > 0:
        logger.info(f"  [SKIP] emergency_log — 이미 {existing}개 존재")
        return

    robot_rows = db.execute(text("SELECT id, robot_code FROM robot ORDER BY id")).fetchall()
    robot_by_code = {r.robot_code: r.id for r in robot_rows}

    REASONS = [
        ("apriltag_timeout", "AprilTag 인식 타임아웃 — 자동 복구"),
        ("sensor_error",     "라이다 일시 오류 — 자동 복구"),
        ("path_deviation",   "경로 이탈 감지 — 재계산 후 복구"),
        ("manual_stop",      "운영자 수동 E-stop — 해제됨"),
    ]

    rng = random.Random(20260522)
    now = datetime.now(timezone.utc)
    rows: list[dict] = []
    for _ in range(15):
        days_ago = rng.randint(0, 29)
        hour = rng.randint(6, 22)
        occ = (now - timedelta(days=days_ago)).replace(
            hour=hour, minute=rng.randint(0, 59), second=0, microsecond=0
        )
        res = occ + timedelta(minutes=rng.randint(2, 45))
        if res > now:
            res = now - timedelta(minutes=rng.randint(5, 60))
            if res <= occ:
                continue
        reason, desc = rng.choice(REASONS)
        code = rng.choice(["robot1", "robot2"])
        rows.append({
            "rid": robot_by_code[code], "reason": reason,
            "desc": desc, "occ": occ, "res": res,
        })

    db.execute(
        text(
            "INSERT INTO emergency_log "
            "(robot_id, task_id, reason, description, occurred_at, resolved_at) "
            "VALUES (:rid, NULL, :reason, :desc, :occ, :res)"
        ),
        rows,
    )

    logger.info(f"  [OK]   emergency_log — {len(rows)}건 삽입 (전부 resolved)")


# ── 7) robot_location_log ─────────────────────────────────────────────────────

def _seed_robot_location_logs(db) -> None:
    """로봇별 최신 위치 1건씩 삽입.

    GET /robots/{id}/location/latest 와 GET /robots/{id} 응답의 last_location
    필드를 즉시 검증할 수 있도록 standby 노드 좌표를 기준으로 채워 둔다.
    robot_location_log 는 TimescaleDB hypertable 이라 (time, robot_id) 복합 PK 다.
    """
    existing = db.execute(text("SELECT COUNT(*) FROM robot_location_log")).scalar()
    if existing > 0:
        logger.info(f"  [SKIP] robot_location_log — 이미 {existing}개 존재")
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

    logger.info(f"  [OK]   robot_location_log — {len(rows)}건 삽입")


# ══════════════════════════════════════════════════════════════════════════════
# 시연맵(C=1) 전용 시드 — 풀맵과 노드 ID 체계가 달라 별도 함수로 분리한다.
# 두 슬롯(slot1=id 1, slot2=id 7)만 존재하므로 records/tasks 도 축소 구성한다.
# ══════════════════════════════════════════════════════════════════════════════

def _seed_demo_apriltag(db) -> None:
    existing = db.execute(text("SELECT COUNT(*) FROM apriltag")).scalar()
    if existing > 0:
        logger.info(f"  [SKIP] apriltag — 이미 {existing}개 존재")
        return

    rows = [
        {"id": nid, "pos_x": x, "pos_y": y, "zone": zone}
        for nid, x, y, zone in build_node_specs(C)
    ]
    db.execute(
        text("INSERT INTO apriltag (id, pos_x, pos_y, zone) VALUES (:id, :pos_x, :pos_y, :zone)"),
        rows,
    )
    logger.info(f"  [OK]   apriltag — {len(rows)}개 삽입 (시연맵 C=1)")


def _seed_demo_robots(db) -> None:
    """시연: 로봇 2대 모두 단일 standby(id 6) 에 배치."""
    existing = db.execute(text("SELECT COUNT(*) FROM robot")).scalar()
    if existing > 0:
        logger.info(f"  [SKIP] robot — 이미 {existing}개 존재")
        return

    # robot1 = leader, robot2 = follower. 마이그레이션 백필 정책
    # ("id 작은 쪽이 leader") 과 일치하도록 명시한다.
    db.execute(
        text(
            "INSERT INTO robot (robot_code, status, current_node_id, robot_role) "
            "VALUES (:code, :status, :node, :role)"
        ),
        [
            {"code": "robot1", "status": "idle", "node": STANDBY_ID, "role": "leader"},
            {"code": "robot2", "status": "idle", "node": STANDBY_ID, "role": "follower"},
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
    logger.info("  [OK]   robot — robot1(leader) ↔ robot2(follower) 페어로 삽입 (둘 다 standby)")


def _seed_demo_parking_slots(db) -> None:
    existing = db.execute(text("SELECT COUNT(*) FROM parking_slot")).scalar()
    if existing > 0:
        logger.info(f"  [SKIP] parking_slot — 이미 {existing}개 존재")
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
    logger.info(f"  [OK]   parking_slot — {len(rows)}개 삽입 (slot1, slot2)")


def _seed_demo_parking_records(db) -> None:
    """시연 슬롯 2개에 맞춰 5건 시드.

    P1-7 ← retrieved(과거) → assigned(현재)  → 최종 status = reserved
    P2-7 ← parked(현재)                       → 최종 status = occupied
    retrieve_requested 상태는 슬롯 부족으로 시연에서 생략.
    """
    existing = db.execute(text("SELECT COUNT(*) FROM parking_record")).scalar()
    if existing > 0:
        logger.info(f"  [SKIP] parking_record — 이미 {existing}개 존재")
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

    logger.info(f"  [OK]   parking_record — {len(records)}건 + 슬롯 상태 동기화")


def _seed_demo_robot_tasks(db) -> None:
    """시연: 55마5555 retrieval flow(5) + 33다3333 entry flow(4) + cancelled 1건."""
    existing = db.execute(text("SELECT COUNT(*) FROM robot_task")).scalar()
    if existing > 0:
        logger.info(f"  [SKIP] robot_task — 이미 {existing}개 존재")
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

    logger.info(f"  [OK]   robot_task — {len(tasks)}건 삽입 (done/cancelled)")


def _seed_demo_emergency_logs(db) -> None:
    """시연: 풀맵과 동일 (슬롯/노드 의존 없음)."""
    existing = db.execute(text("SELECT COUNT(*) FROM emergency_log")).scalar()
    if existing > 0:
        logger.info(f"  [SKIP] emergency_log — 이미 {existing}개 존재")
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

    logger.info(f"  [OK]   emergency_log — {len(logs)}건 삽입 (resolved 2 / 미해결 2)")


def _seed_demo_robot_location_logs(db) -> None:
    """시연: 두 로봇 모두 standby 좌표 (0, 0) 로 초기 배치."""
    existing = db.execute(text("SELECT COUNT(*) FROM robot_location_log")).scalar()
    if existing > 0:
        logger.info(f"  [SKIP] robot_location_log — 이미 {existing}개 존재")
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

    logger.info(f"  [OK]   robot_location_log — {len(rows)}건 삽입")


# ── entrypoint ────────────────────────────────────────────────────────────────

def seed() -> None:
    logger.info(f"=== 초기 데이터 삽입 시작 (PARKING_COLS={C}) ===")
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

    logger.info("=== 완료 ===")


if __name__ == "__main__":
    seed()
