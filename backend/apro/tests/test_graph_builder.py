"""graph/builder.py 변경 사항 검증.

대상 변경:
  1) _build_full_edges 슬롯 행 가로 엣지 제거 (P1~P4 슬롯끼리·슬롯↔corr_pX 단절)
  2) _block_occupied_slots 점유 슬롯 엣지 완전 제거 (페널티 → hard block)
  3) rebuild_graph 헬퍼 — app.state.graph 를 새 인스턴스로 교체, 실패해도 무중단
"""
from unittest.mock import MagicMock, patch

import networkx as nx
import pytest

from graph.builder import (
    build_mock_graph,
    full_node_ids,
    rebuild_graph,
    _block_occupied_slots,
    PARKING_COLS,
    STANDBY_ID,
    ENTRY_ID,
    EXIT_ID,
)


# ── 1) 토폴로지 — 슬롯 행 가로 엣지 제거 ──────────────────────────────────────

@pytest.mark.parametrize("C", [2, 4, 7])
def test_slot_rows_have_no_horizontal_edges(C):
    """P1/P2/P3/P4 슬롯 행 내부의 가로 엣지가 모두 제거되어 있다."""
    G = build_mock_graph(cols=C)
    ids = full_node_ids(C)

    for row_key in ("p1", "p2", "p3", "p4"):
        row = ids[row_key]
        for i in range(len(row) - 1):
            assert not G.has_edge(row[i], row[i + 1]), (
                f"슬롯 행 {row_key} 의 가로 엣지가 남아 있음: {row[i]}↔{row[i+1]}"
            )


@pytest.mark.parametrize("C", [2, 4, 7])
def test_slot_last_col_not_connected_to_cx(C):
    """슬롯 행의 마지막 컬럼이 같은 행 cx 노드(corr_pX)와 연결되지 않는다."""
    G = build_mock_graph(cols=C)
    ids = full_node_ids(C)

    pairs = [
        (ids["p1"][-1], ids["corr_p1"]),
        (ids["p2"][-1], ids["corr_p2"]),
        (ids["p3"][-1], ids["corr_p3"]),
        (ids["p4"][-1], ids["corr_p4"]),
    ]
    for slot_last, cx in pairs:
        assert not G.has_edge(slot_last, cx), (
            f"슬롯↔cx 가로 엣지가 남아 있음: {slot_last}↔{cx}"
        )


@pytest.mark.parametrize("C", [2, 4, 7])
def test_aisle_rows_keep_horizontal_chain(C):
    """Aisle1/Aisle2 통로 행은 가로 체인 + 행 끝 cx 노드 연결 유지."""
    G = build_mock_graph(cols=C)
    ids = full_node_ids(C)

    a1 = ids["aisle1"] + [ids["aisle1_r"]]
    a2 = ids["aisle2"] + [ids["aisle2_r"]]

    for chain in (a1, a2):
        for i in range(len(chain) - 1):
            assert G.has_edge(chain[i], chain[i + 1]), (
                f"통로 행 가로 엣지 누락: {chain[i]}↔{chain[i+1]}"
            )


@pytest.mark.parametrize("C", [2, 4, 7])
def test_vertical_columns_intact(C):
    """같은 슬롯 컬럼의 수직 체인은 유지 (P2↔P3 통로 없이 직접 포함)."""
    G = build_mock_graph(cols=C)
    ids = full_node_ids(C)

    for i in range(C):
        pairs = [
            (ids["p1"][i],     ids["aisle1"][i]),
            (ids["aisle1"][i], ids["p2"][i]),
            (ids["p2"][i],     ids["p3"][i]),
            (ids["p3"][i],     ids["aisle2"][i]),
            (ids["aisle2"][i], ids["p4"][i]),
        ]
        for u, v in pairs:
            assert G.has_edge(u, v), f"수직 엣지 누락: col={i} {u}↔{v}"


def test_cx_spine_and_zx_branches():
    """cx 척추 수직 체인 + zx 가지(entry/standby/exit→cx) 유지."""
    G = build_mock_graph(cols=PARKING_COLS)
    ids = full_node_ids(PARKING_COLS)

    cx = [
        ids["corr_p1"], ids["aisle1_r"], ids["corr_p2"],
        ids["corr_p3"], ids["aisle2_r"], ids["corr_p4"],
    ]
    for i in range(len(cx) - 1):
        assert G.has_edge(cx[i], cx[i + 1]), f"cx 척추 엣지 누락: {cx[i]}↔{cx[i+1]}"

    # zx 가지 — entry/standby/exit 는 같은 행 cx 노드와만 연결.
    assert G.has_edge(ENTRY_ID,   ids["corr_p1"])
    assert G.has_edge(STANDBY_ID, ids["aisle1_r"])
    assert G.has_edge(EXIT_ID,    ids["corr_p2"])

    # zx 컬럼 내부 수직 연결은 없음.
    assert not G.has_edge(ENTRY_ID, STANDBY_ID)
    assert not G.has_edge(STANDBY_ID, EXIT_ID)


@pytest.mark.parametrize("C", [2, 4, 7])
def test_slot_reachable_only_via_vertical(C):
    """슬롯 노드는 같은 컬럼 통로 노드들로만 도달 가능해야 한다.

    슬롯 도착 직전 노드(neighbor)가 같은 컬럼 i 의 통로 행 노드뿐이어야 함을 검사.
    """
    G = build_mock_graph(cols=C)
    ids = full_node_ids(C)

    for row_key in ("p1", "p2", "p3", "p4"):
        for i, nid in enumerate(ids[row_key]):
            for nbr in G.neighbors(nid):
                # 이웃은 같은 컬럼 i 의 위/아래 행 노드여야 한다.
                col_neighbors = {
                    ids["p1"][i], ids["aisle1"][i], ids["p2"][i],
                    ids["p3"][i], ids["aisle2"][i], ids["p4"][i],
                }
                col_neighbors.discard(nid)
                assert nbr in col_neighbors, (
                    f"슬롯 {row_key}[{i}]={nid} 의 이웃 {nbr} 가 같은 컬럼이 아님"
                )


# ── 2) 점유 슬롯 hard block — _block_occupied_slots ─────────────────────────

def _fake_db_with_occupied(occupied_apriltag_ids):
    """SELECT apriltag_id FROM parking_slot WHERE status='occupied' 를 흉내."""
    db = MagicMock()
    rows = [MagicMock(apriltag_id=aid) for aid in occupied_apriltag_ids]
    db.execute.return_value.fetchall.return_value = rows
    return db


def test_block_occupied_removes_only_slot_to_slot_edges():
    """점유 슬롯 ↔ 다른 슬롯 엣지만 제거, 슬롯 ↔ 통로 엣지는 유지된다.

    P2[i] 점유 시 P2↔P3 (유일한 슬롯↔슬롯) 만 제거되고, P2↔A1 통로 엣지는
    살아 있어야 retrieval 로봇이 진입 가능.
    """
    C = PARKING_COLS
    G = build_mock_graph(cols=C)
    ids = full_node_ids(C)

    occupied_node = ids["p2"][0]
    db = _fake_db_with_occupied([occupied_node])
    _block_occupied_slots(G, db)

    assert occupied_node in G.nodes, "점유 슬롯 노드 자체는 보존되어야 한다"
    # P2↔P3 (slot↔slot) 는 제거
    assert not G.has_edge(occupied_node, ids["p3"][0]), (
        "점유 슬롯과 인접 슬롯 사이 엣지는 제거되어야 한다"
    )
    # P2↔A1 (slot↔aisle) 는 유지
    assert G.has_edge(occupied_node, ids["aisle1"][0]), (
        "점유 슬롯과 통로 사이 엣지는 retrieval 진입을 위해 유지되어야 한다"
    )


def test_block_occupied_keeps_slot_reachable_for_retrieval():
    """점유 슬롯은 dijkstra 로 통로에서 여전히 도달 가능해야 한다 (출차 시나리오)."""
    C = PARKING_COLS
    G = build_mock_graph(cols=C)
    ids = full_node_ids(C)

    occupied = ids["p2"][3]
    db = _fake_db_with_occupied([occupied])
    _block_occupied_slots(G, db)

    # standby → 점유 슬롯 경로가 존재해야 retrieval 로봇이 lift 하러 갈 수 있다
    path = nx.dijkstra_path(G, STANDBY_ID, occupied, weight="weight")
    assert path[0] == STANDBY_ID
    assert path[-1] == occupied
    # 경로의 마지막 직전 노드는 통로 노드여야 함 (슬롯끼리 진입은 금지됨)
    last_hop = path[-2]
    assert G.nodes[last_hop].get("zone") != "slot", (
        f"점유 슬롯으로의 진입은 통로에서만 — 마지막 hop={last_hop} 이 슬롯이면 안 됨"
    )


def test_block_occupied_blocks_pass_through_between_slots():
    """점유 슬롯을 관통하는 슬롯↔슬롯 경로는 우회되어야 한다."""
    C = PARKING_COLS
    G = build_mock_graph(cols=C)
    ids = full_node_ids(C)

    # P2[2] 가 점유 — 정상 그래프에서는 P3[2]→P2[2]→A1[2] 같은 관통 가능했음
    occupied = ids["p2"][2]
    db = _fake_db_with_occupied([occupied])
    _block_occupied_slots(G, db)

    # P3[2] → A1[2] 경로 — 정상이라면 P3→P2→A1 (3홉), 점유 시 우회 필요
    path = nx.dijkstra_path(G, ids["p3"][2], ids["aisle1"][2], weight="weight")
    assert occupied not in path, (
        f"점유 슬롯 {occupied} 가 관통 경로에 포함되어선 안 됨. path={path}"
    )


def test_block_occupied_p1_p4_slot_has_no_slot_neighbors_noop():
    """P1/P4 점유는 슬롯 이웃이 없어 제거할 엣지가 0 — 토폴로지 변화 0."""
    C = PARKING_COLS
    G = build_mock_graph(cols=C)
    ids = full_node_ids(C)

    edges_before = G.number_of_edges()
    occupied = ids["p1"][3]
    db = _fake_db_with_occupied([occupied])
    _block_occupied_slots(G, db)

    assert G.number_of_edges() == edges_before, (
        "P1 점유는 슬롯↔슬롯 이웃 없음 → 제거 엣지 0"
    )


def test_block_occupied_unknown_node_id_is_noop():
    """그래프에 없는 apriltag_id 가 점유로 와도 예외 없이 무시한다."""
    G = build_mock_graph(cols=PARKING_COLS)
    edges_before = G.number_of_edges()

    db = _fake_db_with_occupied([99999])
    _block_occupied_slots(G, db)

    assert G.number_of_edges() == edges_before


# ── 3) rebuild_graph — app.state.graph 교체 ────────────────────────────────

def test_rebuild_graph_swaps_app_state_graph():
    """rebuild_graph 호출 시 app.state.graph 가 새 인스턴스로 교체된다."""
    app = MagicMock()
    old_graph = MagicMock(spec=nx.Graph)
    app.state.graph = old_graph

    new_graph = nx.Graph()
    new_graph.add_node(1)

    # build_graph 내부의 DB 의존성을 차단하고 결과를 강제 주입
    with patch("graph.builder.build_graph", return_value=new_graph) as mock_build, \
         patch("database.SessionLocal") as mock_session_cls:
        mock_session = MagicMock()
        mock_session_cls.return_value = mock_session

        rebuild_graph(app)

    assert app.state.graph is new_graph, "그래프가 새 인스턴스로 교체되어야 한다"
    assert app.state.graph is not old_graph
    mock_build.assert_called_once()
    mock_session.close.assert_called_once()


def test_rebuild_graph_keeps_old_graph_on_failure():
    """build_graph 가 실패하면 기존 app.state.graph 가 그대로 유지된다."""
    app = MagicMock()
    old_graph = MagicMock(spec=nx.Graph)
    app.state.graph = old_graph

    with patch("graph.builder.build_graph", side_effect=RuntimeError("boom")), \
         patch("database.SessionLocal") as mock_session_cls:
        mock_session = MagicMock()
        mock_session_cls.return_value = mock_session

        # 예외를 swallow 하고 정상 리턴해야 한다.
        rebuild_graph(app)

    assert app.state.graph is old_graph, "리빌드 실패 시 기존 그래프가 유지되어야 한다"
    mock_session.close.assert_called_once()


# ── 4) 기존 토폴로지 회귀 — 풀맵 노드/엣지 카운트 sanity ────────────────────

def test_full_map_default_cols_node_count():
    """기본 C=7 풀맵 노드 수는 51 (51-node spec 보존)."""
    G = build_mock_graph(cols=PARKING_COLS)
    assert G.number_of_nodes() == 51
