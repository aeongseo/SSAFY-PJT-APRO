import logging
import math
import networkx as nx
from sqlalchemy import text
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)

# 열 수 설정: 1 = 시연 맵 (실제 9태그), 7 = 풀맵 시뮬 (51노드)
PARKING_COLS: int = 7

# 풀맵(C>=2) 시뮬 좌표 합성에 쓰는 m 단위 간격
SLOT_COL_GAP_M: float = 0.5    # 슬롯 컬럼 간 간격
SLOT_CX_GAP_M:  float = 0.7    # 가장 우측 슬롯 컬럼 ↔ 통로(cx)
CX_ZX_GAP_M:    float = 0.875  # 통로(cx) ↔ 우측 컬럼(zx)
P_AISLE_GAP_M:  float = 0.875  # 주차 행 ↔ 통로 행
P2_P3_GAP_M:    float = 0.85   # P2 ↔ P3 (사이 통로 없음)

# 노드 명세 타입 — (id, x[m], y[m], zone or None)
NodeSpec = tuple[int, float, float, "str | None"]


# 시연맵(C=1) 9태그 — id 1~9 row-major, 실측 m 좌표.
# 통로 노드(id 2, 4, 5, 8) 는 zone=None.
DEMO_TAGS: list[NodeSpec] = [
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


def _load_nodes(G: nx.Graph, db: Session) -> None:
    # apriltag 테이블 전체를 조회해서 결과 목록을 rows에 저장
    rows = db.execute(text("SELECT id, pos_x, pos_y, zone FROM apriltag")).fetchall() # fetchall(): 모든 행을 한 번에 반환
    for row in rows:
        # 각 태그를 그래프에 노드로 추가
        G.add_node(row.id, pos_x=row.pos_x, pos_y=row.pos_y, zone=row.zone)


def _euclidean(G: nx.Graph, u: int, v: int) -> float:
    # 두 노드의 좌표를 꺼내 유클리드 거리를 반환
    u_data = G.nodes[u]
    v_data = G.nodes[v]
    return math.sqrt((u_data["pos_x"] - v_data["pos_x"]) ** 2 + (u_data["pos_y"] - v_data["pos_y"]) ** 2)


def _add_edge(G: nx.Graph, u: int, v: int) -> None:
    G.add_edge(u, v, weight=_euclidean(G, u, v))


# 시연맵(C=1) — 3×3 row-major. id 1~9 고정:
#   1(slot1)     2        - 3(entry)
#       │         │
#   4         - 5        - 6(standby)
#       │         │
#   7(slot2)     8        - 9(exit)
# entry/standby/exit (3, 6, 9) 는 zx 컬럼 내부 수직 연결 없음 — 같은 행 통로와만 연결.
# slot 노드(1, 7) 는 같은 행 통로와의 가로 edge 를 갖지 않는다. 차를 슬롯에 넣을 때
# 페어 로봇이 슬롯 정면에서 vertical 방향으로만 진입할 수 있다는 물리 제약 반영.
# 결과: slot1↔2, slot2↔8 edge 제거. slot 은 vertical edge(1↔4, 4↔7)로만 도달.
def _build_demo_edges(G: nx.Graph) -> None:
    horizontal = [(2, 3), (4, 5), (5, 6), (8, 9)]
    vertical   = [(1, 4), (4, 7), (2, 5), (5, 8)]
    for u, v in horizontal + vertical:
        _add_edge(G, u, v)


# 풀맵(C>=2) ID 체계 — 시연 9태그(id 1~9)는 우측 3×3 에 예약.
# 나머지 노드는 id 10+ row-major.
#
# 우측 3×3 (id 1~9):
#   id 1 = (slot col C-1, P1)   slot1
#   id 2 = (cx, P1)             corr_p1
#   id 3 = (zx, P1)             entry
#   id 4 = (slot col C-1, Aisle1)
#   id 5 = (cx, Aisle1)         aisle1_r
#   id 6 = (zx, Aisle1)         standby   (단일)
#   id 7 = (slot col C-1, P2)   slot2
#   id 8 = (cx, P2)             corr_p2
#   id 9 = (zx, P2)             exit
SLOT1_ID    = 1
CORR_P1_ID  = 2
ENTRY_ID    = 3
A1_LAST_ID  = 4
AISLE1_R_ID = 5
STANDBY_ID  = 6
SLOT2_ID    = 7
CORR_P2_ID  = 8
EXIT_ID     = 9


def full_node_ids(cols: int) -> dict[str, list[int] | int]:
    """C>=2 풀맵의 노드 ID 매핑을 반환한다. seed.py 와 공유하는 단일 진실의 원천."""
    C = cols
    nid = 10
    p1_left,     nid = list(range(nid, nid + C - 1)), nid + (C - 1)
    aisle1_left, nid = list(range(nid, nid + C - 1)), nid + (C - 1)
    p2_left,     nid = list(range(nid, nid + C - 1)), nid + (C - 1)
    p3,          nid = list(range(nid, nid + C)),     nid + C
    aisle2,      nid = list(range(nid, nid + C)),     nid + C
    p4,          nid = list(range(nid, nid + C)),     nid + C
    aisle2_r,    nid = nid, nid + 1
    corr_p3,     nid = nid, nid + 1
    corr_p4,     nid = nid, nid + 1

    return {
        "p1":       p1_left     + [SLOT1_ID],     # P1 col 0..C-1
        "aisle1":   aisle1_left + [A1_LAST_ID],   # Aisle1 col 0..C-1
        "p2":       p2_left     + [SLOT2_ID],     # P2 col 0..C-1
        "p3":       p3,
        "aisle2":   aisle2,
        "p4":       p4,
        "corr_p1":  CORR_P1_ID,
        "aisle1_r": AISLE1_R_ID,
        "corr_p2":  CORR_P2_ID,
        "corr_p3":  corr_p3,
        "aisle2_r": aisle2_r,
        "corr_p4":  corr_p4,
        "entry":    ENTRY_ID,
        "standby":  STANDBY_ID,
        "exit":     EXIT_ID,
    }


def _build_full_edges(G: nx.Graph, cols: int) -> None:
    C = cols
    ids = full_node_ids(C)

    # 수평 엣지: 통로 행(Aisle1/Aisle2)만 — 슬롯 행(P1~P4)은 슬롯 간 가로 이동 금지.
    # 슬롯에는 페어 로봇이 정면(수직)으로만 진입할 수 있다는 물리 제약 반영
    # (시연맵 _build_demo_edges 와 동일 정책). 슬롯은 수직 엣지로만 도달.
    rows = [
        ids["aisle1"] + [ids["aisle1_r"]],
        ids["aisle2"] + [ids["aisle2_r"]],
    ]
    for row in rows:
        for i in range(len(row) - 1):
            _add_edge(G, row[i], row[i + 1])

    # 수직 엣지: 같은 슬롯 컬럼 내 인접 행 (P2↔P3 는 통로 없이 직접)
    for i in range(C):
        pairs = [
            (ids["p1"][i],     ids["aisle1"][i]),
            (ids["aisle1"][i], ids["p2"][i]),
            (ids["p2"][i],     ids["p3"][i]),
            (ids["p3"][i],     ids["aisle2"][i]),
            (ids["aisle2"][i], ids["p4"][i]),
        ]
        for u, v in pairs:
            _add_edge(G, u, v)

    # cx 컬럼 수직 척추: corr_p1 ↔ aisle1_r ↔ corr_p2 ↔ corr_p3 ↔ aisle2_r ↔ corr_p4
    cx_chain = [
        ids["corr_p1"], ids["aisle1_r"], ids["corr_p2"],
        ids["corr_p3"], ids["aisle2_r"], ids["corr_p4"],
    ]
    for i in range(len(cx_chain) - 1):
        _add_edge(G, cx_chain[i], cx_chain[i + 1])

    # zx 노드(entry/standby/exit) → 같은 행 cx 노드와만 연결.
    # zx 컬럼 내부 수직 연결 없음.
    _add_edge(G, ids["entry"],   ids["corr_p1"])
    _add_edge(G, ids["standby"], ids["aisle1_r"])
    _add_edge(G, ids["exit"],    ids["corr_p2"])


def _build_edges(G: nx.Graph, cols: int) -> None:
    if cols == 1:
        _build_demo_edges(G)
    else:
        _build_full_edges(G, cols)


def build_node_specs(cols: int) -> list[NodeSpec]:
    """모든 노드의 (id, x, y, zone) 명세를 반환한다.

    seed.py(DB INSERT) 와 test_viz.py(인메모리 mock 그래프) 가 공유하는
    좌표·zone 매핑의 단일 진실의 원천.
    """
    if cols == 1:
        return list(DEMO_TAGS)

    C = cols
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

    specs: list[NodeSpec] = []

    # 슬롯 행 (P1/P2/P3/P4) — 슬롯 컬럼 노드 zone="slot"
    for i, nid in enumerate(ids["p1"]): specs.append((nid, x_slot[i], y_p1, "slot"))
    for i, nid in enumerate(ids["p2"]): specs.append((nid, x_slot[i], y_p2, "slot"))
    for i, nid in enumerate(ids["p3"]): specs.append((nid, x_slot[i], y_p3, "slot"))
    for i, nid in enumerate(ids["p4"]): specs.append((nid, x_slot[i], y_p4, "slot"))

    # 통로 행 (Aisle1/Aisle2) — 모든 노드 zone=None
    for i, nid in enumerate(ids["aisle1"]): specs.append((nid, x_slot[i], y_aisle1, None))
    for i, nid in enumerate(ids["aisle2"]): specs.append((nid, x_slot[i], y_aisle2, None))

    # cx 컬럼 통로 노드 — zone=None
    specs.append((ids["corr_p1"],  x_cx, y_p1,     None))
    specs.append((ids["aisle1_r"], x_cx, y_aisle1, None))
    specs.append((ids["corr_p2"],  x_cx, y_p2,     None))
    specs.append((ids["corr_p3"],  x_cx, y_p3,     None))
    specs.append((ids["aisle2_r"], x_cx, y_aisle2, None))
    specs.append((ids["corr_p4"],  x_cx, y_p4,     None))

    # zx 컬럼 — entry / standby / exit (단일 standby)
    specs.append((ids["entry"],   x_zx, y_p1,     "entry"))
    specs.append((ids["standby"], x_zx, y_aisle1, "standby"))
    specs.append((ids["exit"],    x_zx, y_p2,     "exit"))

    return specs


def build_mock_graph(cols: int = PARKING_COLS) -> nx.Graph:
    """DB 없이 cols 에 맞는 노드·엣지를 갖춘 그래프를 만든다.

    test_viz / 단위 테스트에서 사용한다. build_graph 와 동일한 토폴로지·좌표를
    재현하므로 시각화·경로탐색 동작이 실제 DB 경로와 일치한다.
    """
    G = nx.Graph()
    for nid, x, y, zone in build_node_specs(cols):
        G.add_node(nid, pos_x=x, pos_y=y, zone=zone)
    _build_edges(G, cols)
    return G


def build_graph(db: Session, cols: int = PARKING_COLS) -> nx.Graph:
    G = nx.Graph()
    _load_nodes(G, db)
    if G.number_of_nodes() == 0:
        raise RuntimeError(
            "apriltag 테이블에 데이터가 없습니다. "
            "서버 시작 전에 seed.py를 먼저 실행하세요."
        )
    _build_edges(G, cols)
    _block_occupied_slots(G, db)
    return G


def _block_occupied_slots(G: nx.Graph, db: Session) -> None:
    # 점유 슬롯의 "관통"만 금지 — 점유 슬롯 ↔ 다른 슬롯 사이의 엣지만 제거한다.
    # 슬롯 ↔ 통로(aisle) / cx 엣지는 유지해 retrieval 로봇이 슬롯에 진입해 lift
    # 할 수 있어야 한다 (slot.status='occupied' 는 출차 lower done 시점에야
    # available 로 바뀌므로, 출차 전 과정 동안 슬롯은 occupied 상태로 남는다).
    #
    # 우리 토폴로지에서 슬롯↔슬롯 직접 엣지는 P2[i]↔P3[i] 가 유일.
    # P1/P4 점유는 슬롯 이웃이 없어 제거 대상 0 (no-op).
    rows = db.execute(
        text("SELECT apriltag_id FROM parking_slot WHERE status = 'occupied'")
    ).fetchall()

    for row in rows:
        node_id = row.apriltag_id
        if node_id not in G.nodes:
            continue
        edges_to_remove = [
            (node_id, neighbor)
            for neighbor in G.neighbors(node_id)
            if G.nodes[neighbor].get("zone") == "slot"
        ]
        G.remove_edges_from(edges_to_remove)


def rebuild_graph(app, cols: int = PARKING_COLS) -> None:
    """슬롯 점유 상태가 바뀐 직후 호출 — 새 세션으로 그래프를 재빌드해 app.state.graph 를 교체.

    _block_occupied_slots 가 점유 슬롯의 엣지를 제거해 통과를 금지하므로,
    점유 occupied↔available 전이가 일어나면 그래프를 다시 만들어야 가용해진 슬롯이
    경로 탐색에 다시 등장한다. 부팅 1회 빌드된 정적 그래프와의 정합성을 맞추는 훅.

    실패해도 기존 app.state.graph 는 유지되므로 경로 탐색은 계속 동작한다 (예외만 로깅).
    """
    # 지연 import: builder ↔ database 모듈 간 임포트 사이클 방지.
    from database import SessionLocal

    db = SessionLocal()
    try:
        new_graph = build_graph(db, cols)
        app.state.graph = new_graph
        logger.info("[graph] 리빌드 완료 | nodes=%d edges=%d", new_graph.number_of_nodes(), new_graph.number_of_edges())
    except Exception:
        logger.exception("[graph] 리빌드 실패 — 기존 그래프 유지")
    finally:
        db.close()
