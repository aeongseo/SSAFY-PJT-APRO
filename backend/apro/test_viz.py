"""
경로 탐색 시각화 테스트 서버.

DB/Redis 없이 graph/builder.py 의 build_mock_graph 로 그래프를 만들고,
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

from graph.builder import (
    PARKING_COLS,
    build_mock_graph,
    full_node_ids,
)
from graph.pathfinder import find_path, serialize_path

app = FastAPI()

C = PARKING_COLS  # 편의 별칭


# ---------------------------------------------------------------------------
# 노드 레이블 — full_node_ids 기반으로 동적 생성
# 시연(C=1) 도 동일 ID 체계라 같은 로직으로 라벨 부여된다.
# ---------------------------------------------------------------------------
def _build_labels() -> dict[int, str]:
    ids = full_node_ids(C) if C >= 2 else None
    lbl: dict[int, str] = {}

    if C == 1:
        # 시연: 9 태그 고정 라벨
        lbl.update({
            1: "P1-1",   2: "통로-1", 3: "Entry",
            4: "A1-1",   5: "A1 코리더", 6: "Standby",
            7: "P2-1",   8: "통로-2", 9: "Exit",
        })
        return lbl

    for i, n in enumerate(ids["p1"]):     lbl[n] = f"P1-{i + 1}"
    for i, n in enumerate(ids["aisle1"]): lbl[n] = f"A1-{i + 1}"
    for i, n in enumerate(ids["p2"]):     lbl[n] = f"P2-{i + 1}"
    for i, n in enumerate(ids["p3"]):     lbl[n] = f"P3-{i + 1}"
    for i, n in enumerate(ids["aisle2"]): lbl[n] = f"A2-{i + 1}"
    for i, n in enumerate(ids["p4"]):     lbl[n] = f"P4-{i + 1}"
    lbl[ids["aisle1_r"]] = "A1 코리더"
    lbl[ids["aisle2_r"]] = "A2 코리더"
    lbl[ids["corr_p1"]]  = "통로-1"
    lbl[ids["corr_p2"]]  = "통로-2"
    lbl[ids["corr_p3"]]  = "통로-3"
    lbl[ids["corr_p4"]]  = "통로-4"
    lbl[ids["entry"]]    = "Entry"
    lbl[ids["standby"]]  = "Standby"
    lbl[ids["exit"]]     = "Exit"
    return lbl


NODE_LABELS: dict[int, str] = _build_labels()


# 출발·도착으로 선택 가능한 노드 (통로/코리더 경유 노드는 제외)
def _build_endpoint_ids() -> set[int]:
    if C == 1:
        # 시연: 슬롯 2 + entry/standby/exit 3 = 5개
        return {1, 3, 6, 7, 9}
    ids = full_node_ids(C)
    return (
        set(ids["p1"]) | set(ids["p2"]) | set(ids["p3"]) | set(ids["p4"])
        | {ids["entry"], ids["standby"], ids["exit"]}
    )


ENDPOINT_IDS: set[int] = _build_endpoint_ids()


# ---------------------------------------------------------------------------
# 인메모리 그래프 — builder 의 공유 헬퍼를 그대로 사용한다.
# 좌표는 m 단위. 프론트 시각화는 /api/graph 응답에서 픽셀로 스케일한다.
# ---------------------------------------------------------------------------
G: nx.Graph = build_mock_graph(C)

# 시각화용 픽셀 스케일 (m → px). 노드 크기 / 화면 비율 고려해 적당히 잡았다.
DISPLAY_SCALE_PX_PER_M: float = 100.0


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
    """그래프 노드·엣지 목록과 열 수를 반환한다. HTML 초기 렌더링에 사용한다.

    G 의 pos_x/pos_y 는 m 단위지만, 시각화용으로 픽셀 좌표(스케일 적용)도 함께 반환한다.
    pos_x_m / pos_y_m: 실제 m 좌표 (디버깅 / 로직 검증용)
    pos_x / pos_y:     픽셀 좌표 (DISPLAY_SCALE_PX_PER_M 배 + y축 반전)
    """
    s = DISPLAY_SCALE_PX_PER_M
    nodes = [
        {
            "id":       n,
            "label":    NODE_LABELS.get(n, str(n)),
            # 픽셀(시각화) — y 축 반전: world y가 위쪽 양수면 화면 y는 아래쪽으로 양수
            "pos_x":    G.nodes[n]["pos_x"] * s,
            "pos_y":    -G.nodes[n]["pos_y"] * s,
            # 원본 m 좌표 (디버깅)
            "pos_x_m":  G.nodes[n]["pos_x"],
            "pos_y_m":  G.nodes[n]["pos_y"],
            "zone":     G.nodes[n]["zone"],
            "endpoint": n in ENDPOINT_IDS,
        }
        for n in G.nodes
    ]
    edges = [
        {"from": u, "to": v, "weight": round(G[u][v]["weight"], 3)}
        for u, v in G.edges
    ]
    return {
        "nodes": nodes,
        "edges": edges,
        "cols":  C,
        "scale_px_per_m": s,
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
