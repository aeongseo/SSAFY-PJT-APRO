"""
경로 탐색 시각화 테스트 서버.

DB/Redis 없이 graph/builder.py 의 PARKING_COLS 를 읽어
합성 좌표(COL_GAP / ROW_GAP 기반)로 목 그래프를 생성하고,
경로 탐색 결과를 웹 브라우저에서 시각적으로 확인한다.

builder.py 에서 PARKING_COLS 를 변경하면 이 서버를 재시작하기만 해도
변경 사항이 바로 반영된다.

실행:
    uvicorn test_viz:app --reload
접속:
    http://localhost:8000
"""

import math
from collections import defaultdict
from typing import Any

import networkx as nx
from fastapi import FastAPI, Query
from fastapi.responses import HTMLResponse, JSONResponse
from pydantic import BaseModel

# builder.py 의 설정값을 공유 — PARKING_COLS 를 바꾸면 여기도 자동 반영
from graph.builder import COL_GAP, PARKING_COLS, ROW_GAP
from graph.pathfinder import find_path, serialize_path

app = FastAPI()

C = PARKING_COLS  # 편의 별칭

# ---------------------------------------------------------------------------
# 노드 ID 계산 — builder.py 와 완전히 동일한 공식
# ---------------------------------------------------------------------------
P1_IDS       = list(range(1,         C + 1))        # P1 슬롯: 1 ~ C
AISLE1_IDS   = list(range(C + 1,     2 * C + 1))    # Aisle1 슬롯: C+1 ~ 2C
AISLE1_R     = 2 * C + 1                             # Aisle1 코리더 (row 2, x=C*COL_GAP)
P2_IDS       = list(range(2 * C + 2, 3 * C + 2))    # P2 슬롯: 2C+2 ~ 3C+1
P3_IDS       = list(range(3 * C + 2, 4 * C + 2))    # P3 슬롯: 3C+2 ~ 4C+1
AISLE2_IDS   = list(range(4 * C + 2, 5 * C + 2))    # Aisle2 슬롯: 4C+2 ~ 5C+1
AISLE2_R     = 5 * C + 2                             # Aisle2 코리더 (row 5, x=C*COL_GAP)
P4_IDS       = list(range(5 * C + 3, 6 * C + 3))    # P4 슬롯: 5C+3 ~ 6C+2
ENTRY        = 6 * C + 3                             # Entry       (row 1, x=(C+1)*COL_GAP)
STANDBY_TOP  = 6 * C + 4                             # Standby 상  (row 3, x=(C+1)*COL_GAP)
STANDBY_BOT  = 6 * C + 5                             # Standby 하  (row 4, x=(C+1)*COL_GAP)
EXIT_NODE    = 6 * C + 6                             # Exit        (row 6, x=(C+1)*COL_GAP)
# 직교 이동을 위한 코리더 중간 노드 (x=C*COL_GAP, 슬롯블록 ↔ 전용구역 사이)
CORR_1       = 6 * C + 7                             # 통로 중간 row 1 (AISLE1_R 위, ENTRY 옆)
CORR_3       = 6 * C + 8                             # 통로 중간 row 3 (STANDBY_TOP 옆)
CORR_4       = 6 * C + 9                             # 통로 중간 row 4 (STANDBY_BOT 옆)
CORR_6       = 6 * C + 10                            # 통로 중간 row 6 (AISLE2_R 아래, EXIT 옆)


# ---------------------------------------------------------------------------
# 노드 레이블 (PARKING_COLS 기반 동적 생성)
# ---------------------------------------------------------------------------
def _build_labels() -> dict[int, str]:
    lbl: dict[int, str] = {}
    for i, n in enumerate(P1_IDS):       lbl[n] = f"P1-{i + 1}"
    for i, n in enumerate(AISLE1_IDS):   lbl[n] = f"A1-{i + 1}"
    lbl[AISLE1_R]    = "A1 코리더"
    for i, n in enumerate(P2_IDS):       lbl[n] = f"P2-{i + 1}"
    for i, n in enumerate(P3_IDS):       lbl[n] = f"P3-{i + 1}"
    for i, n in enumerate(AISLE2_IDS):   lbl[n] = f"A2-{i + 1}"
    lbl[AISLE2_R]    = "A2 코리더"
    for i, n in enumerate(P4_IDS):       lbl[n] = f"P4-{i + 1}"
    lbl[ENTRY]       = "Entry"
    lbl[STANDBY_TOP] = "Standby 상"
    lbl[STANDBY_BOT] = "Standby 하"
    lbl[EXIT_NODE]   = "Exit"
    lbl[CORR_1]      = "통로-1"
    lbl[CORR_3]      = "통로-3"
    lbl[CORR_4]      = "통로-4"
    lbl[CORR_6]      = "통로-6"
    return lbl


NODE_LABELS: dict[int, str] = _build_labels()

# 출발·도착으로 선택 가능한 노드 (통로/코리더 경유 노드는 제외)
ENDPOINT_IDS: set[int] = (
    set(P1_IDS) | set(P2_IDS) | set(P3_IDS) | set(P4_IDS)
    | {ENTRY, STANDBY_TOP, STANDBY_BOT, EXIT_NODE}
)
# CORR_* 노드는 경유 전용 — ENDPOINT_IDS 에 포함하지 않음


# ---------------------------------------------------------------------------
# 목 그래프 생성
#
# builder.py 와 동일한 노드 ID · 엣지 구조를 사용하되,
# DB 없이 COL_GAP / ROW_GAP 기반의 합성 좌표를 할당한다.
#
# 좌표 레이아웃 (y 위→아래, 모든 엣지는 수평 or 수직):
#
#   row 1  y=1*RG  P1[1..C]         CORR_1(cx)  ENTRY(zx)
#   row 2  y=2*RG  AISLE1[C+1..2C]  AISLE1_R(cx)
#   row 3  y=3*RG  P2[2C+2..3C+1]   CORR_3(cx)  STANDBY_TOP(zx)
#   row 4  y=4*RG  P3[3C+2..4C+1]   CORR_4(cx)  STANDBY_BOT(zx)
#   row 5  y=5*RG  AISLE2[4C+2..5C+1] AISLE2_R(cx)
#   row 6  y=6*RG  P4[5C+3..6C+2]   CORR_6(cx)  EXIT(zx)
#
# x = col_index * COL_GAP   슬롯 열 (0 ~ (C-1)*COL_GAP)
# x = C * COL_GAP     (cx)  통로 중간 노드 열 (AISLE_R, CORR_*)
# x = (C+1) * COL_GAP (zx)  전용 구역 열 (ENTRY, STANDBY, EXIT)
#
# 우측 직교 코리더 연결:
#   수평: ENTRY ↔ CORR_1 (row 1)
#         STANDBY_TOP ↔ CORR_3 (row 3)
#         STANDBY_BOT ↔ CORR_4 (row 4)
#         EXIT ↔ CORR_6 (row 6)
#   수직: CORR_1 ↔ AISLE1_R ↔ CORR_3 ↔ CORR_4 ↔ AISLE2_R ↔ CORR_6
# ---------------------------------------------------------------------------
def build_mock_graph() -> nx.Graph:
    G   = nx.Graph()
    cx  = C * COL_GAP        # 통로 중간 노드 x 좌표
    zx  = (C + 1) * COL_GAP  # Entry/Standby/Exit 전용 구역 x 좌표

    def add_row(ids: list[int], y: float, zone: str) -> None:
        for i, nid in enumerate(ids):
            G.add_node(nid, pos_x=i * COL_GAP, pos_y=y, zone=zone)

    def add_edge(u: int, v: int) -> None:
        d = math.sqrt(
            (G.nodes[u]["pos_x"] - G.nodes[v]["pos_x"]) ** 2
            + (G.nodes[u]["pos_y"] - G.nodes[v]["pos_y"]) ** 2
        )
        G.add_edge(u, v, weight=d)

    def add_row_edges(ids: list[int]) -> None:
        for i in range(len(ids) - 1):
            add_edge(ids[i], ids[i + 1])

    # ── 슬롯 행 노드 추가
    add_row(P1_IDS,     1 * ROW_GAP, "slot")
    add_row(AISLE1_IDS, 2 * ROW_GAP, "slot")
    add_row(P2_IDS,     3 * ROW_GAP, "slot")
    add_row(P3_IDS,     4 * ROW_GAP, "slot")
    add_row(AISLE2_IDS, 5 * ROW_GAP, "slot")
    add_row(P4_IDS,     6 * ROW_GAP, "slot")

    # ── 통로 연결점 (x=cx, 슬롯블록 ↔ 전용구역 사이 수직 척추)
    G.add_node(CORR_1,    pos_x=cx, pos_y=1 * ROW_GAP, zone="slot")  # row 1
    G.add_node(AISLE1_R,  pos_x=cx, pos_y=2 * ROW_GAP, zone="slot")  # row 2
    G.add_node(CORR_3,    pos_x=cx, pos_y=3 * ROW_GAP, zone="slot")  # row 3
    G.add_node(CORR_4,    pos_x=cx, pos_y=4 * ROW_GAP, zone="slot")  # row 4
    G.add_node(AISLE2_R,  pos_x=cx, pos_y=5 * ROW_GAP, zone="slot")  # row 5
    G.add_node(CORR_6,    pos_x=cx, pos_y=6 * ROW_GAP, zone="slot")  # row 6

    # ── 전용 구역 노드 (x=zx, Entry / Standby / Exit)
    G.add_node(ENTRY,       pos_x=zx, pos_y=1 * ROW_GAP, zone="entry")    # row 1
    G.add_node(STANDBY_TOP, pos_x=zx, pos_y=3 * ROW_GAP, zone="standby")  # row 3
    G.add_node(STANDBY_BOT, pos_x=zx, pos_y=4 * ROW_GAP, zone="standby")  # row 4
    G.add_node(EXIT_NODE,   pos_x=zx, pos_y=6 * ROW_GAP, zone="exit")     # row 6

    # ── 수평 엣지: 슬롯 행 (같은 행 인접 노드)
    add_row_edges(P1_IDS)
    add_row_edges(AISLE1_IDS + [AISLE1_R])   # 마지막 Aisle1 슬롯 ↔ AISLE1_R
    add_row_edges(P2_IDS)
    add_row_edges(P3_IDS)
    add_row_edges(AISLE2_IDS + [AISLE2_R])   # 마지막 Aisle2 슬롯 ↔ AISLE2_R
    add_row_edges(P4_IDS)

    # ── 수직 엣지: 슬롯 열 (같은 열 인접 행)
    for i in range(C):
        for u, v in [
            (P1_IDS[i],     AISLE1_IDS[i]),
            (AISLE1_IDS[i], P2_IDS[i]),
            (P2_IDS[i],     P3_IDS[i]),
            (P3_IDS[i],     AISLE2_IDS[i]),
            (AISLE2_IDS[i], P4_IDS[i]),
        ]:
            add_edge(u, v)

    # ── 우측 직교 코리더
    # 수직 척추 (x=cx, row 1 → row 6)
    vert = [CORR_1, AISLE1_R, CORR_3, CORR_4, AISLE2_R, CORR_6]
    for i in range(len(vert) - 1):
        add_edge(vert[i], vert[i + 1])

    # 수평 팔 (각 행에서 cx ↔ zx)
    add_edge(ENTRY,       CORR_1)        # row 1
    add_edge(STANDBY_TOP, CORR_3)        # row 3
    add_edge(STANDBY_BOT, CORR_4)        # row 4
    add_edge(EXIT_NODE,   CORR_6)        # row 6

    return G


G: nx.Graph = build_mock_graph()


# ---------------------------------------------------------------------------
# 인메모리 예약 시스템 (Redis 대체 — 테스트 전용)
# ---------------------------------------------------------------------------
_reservations: dict[int, list[dict[str, Any]]] = defaultdict(list)

BUFFER    = 0.5   # 충돌 판정 버퍼 (초)
MAX_RETRY = 10    # 최대 재시도 횟수 (스마트 점프 방식이므로 실제 반복은 적음)


def _check_conflict(node_id: int, robot_id: str, t_start: float, t_end: float) -> bool:
    """node_id 예약 목록에서 robot_id와 충돌하는 예약이 있으면 True를 반환한다."""
    for e in _reservations[node_id]:
        if e["robot_id"] == robot_id:
            continue
        if t_start < e["t_end"] + BUFFER and t_end > e["t_start"] - BUFFER:
            return True
    return False


def _build_timing(
    path: list[dict[str, Any]],
    t_start: float,
    speed: float,
) -> list[dict[str, Any]]:
    """
    경로 각 노드의 예상 도착·출발 시각을 계산해 타이밍 목록을 반환한다.
    이동 시간 = 유클리드 거리 / speed
    마지막 노드는 60초 점유(주차 대기)로 고정한다.
    """
    timing = []
    t = t_start
    for i, node in enumerate(path):
        if i < len(path) - 1:
            nxt  = path[i + 1]
            dist = math.sqrt(
                (nxt["pos_x"] - node["pos_x"]) ** 2
                + (nxt["pos_y"] - node["pos_y"]) ** 2
            )
            t_dep = t + dist / speed
        else:
            t_dep = t + 60.0
        timing.append({
            "node_id":  node["apriltag_id"],
            "t_arrive": round(t, 3),
            "t_depart": round(t_dep, 3),
        })
        t = t_dep
    return timing


def _reserve(robot_id: str, timing: list[dict[str, Any]]) -> None:
    """타이밍 목록을 인메모리 예약 저장소에 등록한다."""
    for entry in timing:
        _reservations[entry["node_id"]].append({
            "robot_id": robot_id,
            "t_start":  entry["t_arrive"],
            "t_end":    entry["t_depart"],
        })


def _find_conflict_free(
    robot_id: str,
    path: list[dict[str, Any]],
    t_start: float,
    speed: float,
) -> tuple[float, int]:
    """
    충돌 없는 출발 시각을 탐색한다.

    [스마트 점프 방식]
    1초씩 고정 증가하는 대신, 충돌이 감지되면 해당 예약이 끝나는 시각으로
    t_current 를 직접 점프시킨다.
    - 60초 주차 점유처럼 긴 예약과의 충돌도 보통 3~5회 안에 해소된다.
    - 경로 전체를 스캔해 가장 늦게 끝나는 충돌을 기준으로 점프한다.

    반환값:
      - t_confirmed : 충돌 없이 확정된 출발 시각
      - attempts    : 실제 재시도 횟수
    """
    t_current = t_start

    for attempt in range(MAX_RETRY):
        conflict       = False
        required_next: float | None = None
        t              = t_current

        for i, node in enumerate(path):
            nid = node["apriltag_id"]
            if i < len(path) - 1:
                nxt  = path[i + 1]
                dist = math.sqrt(
                    (nxt["pos_x"] - node["pos_x"]) ** 2
                    + (nxt["pos_y"] - node["pos_y"]) ** 2
                )
                t_dep = t + dist / speed
            else:
                t_dep = t + 60.0

            # 이 노드의 모든 충돌 예약을 확인 — break 없이 전체 스캔
            for e in _reservations[nid]:
                if e["robot_id"] == robot_id:
                    continue
                if t < e["t_end"] + BUFFER and t_dep > e["t_start"] - BUFFER:
                    conflict = True
                    # 역산: 이 노드 도착 시 충돌을 피하기 위한 t_current 최솟값
                    #   t_arrive_i = t_current + offset  (offset = t - t_current)
                    #   필요 조건: t_current + offset >= e["t_end"] + BUFFER
                    #   => t_current >= e["t_end"] + BUFFER - offset
                    offset   = t - t_current
                    required = e["t_end"] + BUFFER - offset
                    if required_next is None or required > required_next:
                        required_next = required

            t = t_dep  # 충돌 여부와 무관하게 다음 노드 타이밍 계산 계속

        if not conflict:
            return t_current, attempt

        # 가장 늦게 끝나는 충돌 시각으로 직접 점프
        t_current = required_next  # type: ignore[assignment]

    raise RuntimeError(
        f"로봇 {robot_id}: {MAX_RETRY}회 재시도 후에도 충돌 없는 경로를 찾지 못했습니다."
    )


# ---------------------------------------------------------------------------
# 요청 스키마
# ---------------------------------------------------------------------------
class RobotInput(BaseModel):
    robot_id: str   # 로봇 식별자 (예: "R1")
    start:    int   # 출발 노드 AprilTag ID
    end:      int   # 도착 노드 AprilTag ID


# ---------------------------------------------------------------------------
# 엔드포인트
# ---------------------------------------------------------------------------

@app.get("/", response_class=HTMLResponse)
def index():
    """시각화 HTML 페이지를 반환한다."""
    with open("static/index.html", encoding="utf-8") as f:
        return HTMLResponse(content=f.read())


@app.get("/api/graph")
def get_graph():
    """그래프 노드·엣지 목록과 열 수를 반환한다. HTML 초기 렌더링에 사용한다."""
    nodes = [
        {
            "id":       n,
            "label":    NODE_LABELS.get(n, str(n)),
            "pos_x":    G.nodes[n]["pos_x"],
            "pos_y":    G.nodes[n]["pos_y"],
            "zone":     G.nodes[n]["zone"],
            "endpoint": n in ENDPOINT_IDS,
        }
        for n in G.nodes
    ]
    edges = [
        {"from": u, "to": v, "weight": round(G[u][v]["weight"], 1)}
        for u, v in G.edges
    ]
    return {
        "nodes": nodes,
        "edges": edges,
        "cols":  C,       # PARKING_COLS 값 — 프론트엔드 레이아웃 계산에 사용
        "col_gap": COL_GAP,
        "row_gap": ROW_GAP,
    }


@app.get("/api/path")
def get_path(start: int, end: int, speed: float = 60.0):
    """
    단일 로봇 경로 탐색.

    반환값:
      - node_ids : 경로 노드 ID 리스트
      - path     : {apriltag_id, pos_x, pos_y} 리스트
      - timing   : {node_id, t_arrive, t_depart} 리스트 (애니메이션용)
    """
    try:
        node_ids = find_path(G, start, end)
        path     = serialize_path(G, node_ids)
        timing   = _build_timing(path, 0.0, speed)
        return {"node_ids": node_ids, "path": path, "timing": timing}
    except ValueError as e:
        return JSONResponse(status_code=400, content={"error": str(e)})
    except Exception:
        return JSONResponse(status_code=404, content={"error": "경로를 찾을 수 없습니다."})


@app.get("/api/multi-path")
def multi_path(
    r1_start: int   = Query(...),
    r1_end:   int   = Query(...),
    r2_start: int   = Query(...),
    r2_end:   int   = Query(...),
    speed:    float = Query(default=60.0),
):
    """
    두 로봇의 충돌 회피 경로를 계산한다.
    /api/multi-path-n 으로 통합 가능하지만 하위 호환성을 위해 유지한다.
    """
    _reservations.clear()

    try:
        r1_nodes  = find_path(G, r1_start, r1_end)
        r1_path   = serialize_path(G, r1_nodes)
        r1_t, _   = _find_conflict_free("R1", r1_path, 0.0, speed)
        r1_timing = _build_timing(r1_path, r1_t, speed)
        _reserve("R1", r1_timing)

        r2_nodes          = find_path(G, r2_start, r2_end)
        r2_path           = serialize_path(G, r2_nodes)
        r2_t, r2_attempts = _find_conflict_free("R2", r2_path, 0.0, speed)
        r2_timing         = _build_timing(r2_path, r2_t, speed)
        _reserve("R2", r2_timing)

        return {
            "robot1": {"node_ids": r1_nodes, "path": r1_path,
                       "t_start": round(r1_t, 3), "timing": r1_timing},
            "robot2": {"node_ids": r2_nodes, "path": r2_path,
                       "t_start": round(r2_t, 3), "timing": r2_timing},
            "conflict_detected": r2_attempts > 0,
            "wait_seconds":      round(r2_t, 1),
        }

    except ValueError as e:
        return JSONResponse(status_code=400, content={"error": str(e)})
    except RuntimeError as e:
        return JSONResponse(status_code=409, content={"error": str(e)})


@app.post("/api/multi-path-n")
def multi_path_n(
    robots: list[RobotInput],
    speed:  float = Query(default=60.0),
):
    """
    N대 로봇의 충돌 회피 경로를 순서대로 계산한다.

    처리 순서:
      1. 예약 저장소 초기화
      2. robots 리스트 순서대로 각 로봇의 경로 계산
      3. 이전 로봇들의 예약과 충돌 확인 → 스마트 점프로 출발 지연 최소화
      4. 확정된 타이밍을 예약에 등록 후 다음 로봇 처리

    반환값:
      robots: [{robot_id, node_ids, path, t_start, timing, conflict_detected, wait_seconds}]
    """
    _reservations.clear()
    results = []

    for robot in robots:
        try:
            node_ids              = find_path(G, robot.start, robot.end)
            path                  = serialize_path(G, node_ids)
            t_confirmed, attempts = _find_conflict_free(robot.robot_id, path, 0.0, speed)
            timing                = _build_timing(path, t_confirmed, speed)
            _reserve(robot.robot_id, timing)

            results.append({
                "robot_id":          robot.robot_id,
                "node_ids":          node_ids,
                "path":              path,
                "t_start":           round(t_confirmed, 3),
                "timing":            timing,
                "conflict_detected": attempts > 0,
                "wait_seconds":      round(t_confirmed, 1),
            })
        except ValueError as e:
            return JSONResponse(status_code=400, content={"error": str(e)})
        except RuntimeError as e:
            return JSONResponse(status_code=409, content={"error": str(e)})

    return {"robots": results}
