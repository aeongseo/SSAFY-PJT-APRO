import math
import networkx as nx
from sqlalchemy import text
from sqlalchemy.orm import Session

# 열 수 설정: 1 = 시연 맵 (실제 9태그), 7 = 풀맵 시뮬 (51노드)
PARKING_COLS: int = 1

# 풀맵(C>=2) 시뮬 좌표 합성에 쓰는 m 단위 간격
SLOT_COL_GAP_M: float = 0.5    # 슬롯 컬럼 간 간격
SLOT_CX_GAP_M:  float = 0.7    # 가장 우측 슬롯 컬럼 ↔ 통로(cx)
CX_ZX_GAP_M:    float = 0.875  # 통로(cx) ↔ 우측 컬럼(zx)
P_AISLE_GAP_M:  float = 0.875  # 주차 행 ↔ 통로 행
P2_P3_GAP_M:    float = 0.85   # P2 ↔ P3 (사이 통로 없음)

# 점유 슬롯 통과 페널티 — m 단위 거리(~0.5~10m)에 비해 압도적으로 크게 설정하여
# 점유 슬롯 우회를 강하게 유도한다. (task: 추후 시뮬 결과 보고 미세조정)
OCCUPIED_SLOT_PENALTY: float = 1000.0

# 레거시 픽셀 단위 상수 — C>=2 경로(test_viz, seed)가 아직 참조하므로 임시 유지.
# task 4 에서 풀맵 빌더 m 단위화 후 제거 예정.
COL_GAP: float = 60.0
ROW_GAP: float = 60.0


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
#   1(slot1) - 2        - 3(entry)
#       │         │
#   4         - 5        - 6(standby)
#       │         │
#   7(slot2) - 8        - 9(exit)
# entry/standby/exit (3, 6, 9) 는 zx 컬럼 내부 수직 연결 없음 — 같은 행 통로와만 연결.
def _build_demo_edges(G: nx.Graph) -> None:
    horizontal = [(1, 2), (2, 3), (4, 5), (5, 6), (7, 8), (8, 9)]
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

    # 수평 엣지: 각 행 슬롯 + 행 끝 cx 노드
    rows = [
        ids["p1"]     + [ids["corr_p1"]],
        ids["aisle1"] + [ids["aisle1_r"]],
        ids["p2"]     + [ids["corr_p2"]],
        ids["p3"]     + [ids["corr_p3"]],
        ids["aisle2"] + [ids["aisle2_r"]],
        ids["p4"]     + [ids["corr_p4"]],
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


def build_graph(db: Session, cols: int = PARKING_COLS) -> nx.Graph:
    G = nx.Graph()
    _load_nodes(G, db)
    if G.number_of_nodes() == 0:
        raise RuntimeError(
            "apriltag 테이블에 데이터가 없습니다. "
            "서버 시작 전에 seed.py를 먼저 실행하세요."
        )
    _build_edges(G, cols)
    _apply_penalties(G, db)
    return G


def _apply_penalties(G: nx.Graph, db: Session) -> None:
    # parking_slot 테이블에서 점유 상태인 슬롯의 apriltag_id 목록 조회
    rows = db.execute(
        text("SELECT apriltag_id FROM parking_slot WHERE status = 'occupied'")
    ).fetchall()

    for row in rows:
        node_id = row.apriltag_id
        if node_id not in G.nodes:
            continue
        # 해당 노드에 연결된 모든 엣지에 페널티 추가 (통과 불가가 아닌 우회 유도)
        for neighbor in G.neighbors(node_id):
            G[node_id][neighbor]["weight"] += OCCUPIED_SLOT_PENALTY
