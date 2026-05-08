import math
import networkx as nx
from sqlalchemy import text
from sqlalchemy.orm import Session

# 열 수 설정: 1 = 시연 맵, 7 = 풀 맵
PARKING_COLS: int = 7

# 노드 간 간격 (픽셀 단위, 추후 m 단위로 교체 시 이 값만 변경)
COL_GAP: float = 60.0
ROW_GAP: float = 60.0

# 점유 슬롯 통과 페널티
OCCUPIED_SLOT_PENALTY: float = 1000.0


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


def _build_edges(G: nx.Graph, cols: int) -> None:
    C = cols

    # --- 행별 노드 ID 목록 계산 ---
    # 각 구역의 ID 범위는 PARKING_COLS(C) 값 하나로 결정됨
    p1        = list(range(1,         C + 1))       # P1 슬롯: 1 ~ C
    aisle1    = list(range(C + 1,     2 * C + 1))   # Aisle1 슬롯: C+1 ~ 2C
    aisle1_r  = 2 * C + 1                            # Aisle1 코리더 노드
    p2        = list(range(2 * C + 2, 3 * C + 2))   # P2 슬롯: 2C+2 ~ 3C+1
    p3        = list(range(3 * C + 2, 4 * C + 2))   # P3 슬롯: 3C+2 ~ 4C+1
    aisle2    = list(range(4 * C + 2, 5 * C + 2))   # Aisle2 슬롯: 4C+2 ~ 5C+1
    aisle2_r  = 5 * C + 2                            # Aisle2 코리더 노드
    p4        = list(range(5 * C + 3, 6 * C + 3))   # P4 슬롯: 5C+3 ~ 6C+2
    entry        = 6 * C + 3                         # Entry       (row 1, zx)
    standby_top  = 6 * C + 4                         # Standby 상  (row 3, zx)
    standby_bot  = 6 * C + 5                         # Standby 하  (row 4, zx)
    exit_node    = 6 * C + 6                         # Exit        (row 6, zx)
    # 직교 이동을 위한 통로 중간 노드 (x=cx 열)
    corr_1       = 6 * C + 7                         # 통로 중간 row 1
    corr_3       = 6 * C + 8                         # 통로 중간 row 3
    corr_4       = 6 * C + 9                         # 통로 중간 row 4
    corr_6       = 6 * C + 10                        # 통로 중간 row 6

    # --- 수평 엣지: 같은 행 내 인접 노드를 순서대로 연결 ---
    def _add_row_edges(row_nodes: list[int]) -> None:
        for i in range(len(row_nodes) - 1):
            u, v = row_nodes[i], row_nodes[i + 1]
            G.add_edge(u, v, weight=_euclidean(G, u, v))

    _add_row_edges(p1)
    _add_row_edges(aisle1 + [aisle1_r])  # 마지막 슬롯 ↔ 코리더 노드 포함
    _add_row_edges(p2)
    _add_row_edges(p3)
    _add_row_edges(aisle2 + [aisle2_r])  # 마지막 슬롯 ↔ 코리더 노드 포함
    _add_row_edges(p4)

    # --- 수직 엣지: 같은 열(col) 내 인접 행끼리 연결 ---
    for i in range(C):
        vertical_pairs = [
            (p1[i],     aisle1[i]),  # P1 ↔ Aisle1
            (aisle1[i], p2[i]),      # Aisle1 ↔ P2
            (p2[i],     p3[i]),      # P2 ↔ P3 (통로 없이 직접 연결)
            (p3[i],     aisle2[i]),  # P3 ↔ Aisle2
            (aisle2[i], p4[i]),      # Aisle2 ↔ P4
        ]
        for u, v in vertical_pairs:
            G.add_edge(u, v, weight=_euclidean(G, u, v))

    # --- 우측 코리더 수직 연결 ---
    # Entry → Aisle1-R → Standby상 → Standby하 → Aisle2-R → Exit 순서로 체인 연결
    corridor_chain = [entry, aisle1_r, standby_top, standby_bot, aisle2_r, exit_node]
    for i in range(len(corridor_chain) - 1):
        u, v = corridor_chain[i], corridor_chain[i + 1]
        G.add_edge(u, v, weight=_euclidean(G, u, v))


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
