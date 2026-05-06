import networkx as nx
import redis as redis_lib
from sqlalchemy.orm import Session

from graph.builder import PARKING_COLS
from graph.pathfinder import find_path_without_conflict
from models.parking_slot import ParkingSlot


def assign_best_slot(
    db: Session,
    G: nx.Graph,
    r: redis_lib.Redis,
    robot_code: str,
    t_start: float = 0.0,
    speed: float = 60.0,
) -> tuple[ParkingSlot, list[dict]]:
    """
    빈 슬롯 중 entry에서 충돌 없이 가장 빠르게 도달할 수 있는 슬롯을 선택한다.

    반환값: (ParkingSlot, serialized_path)
    예외: RuntimeError — 배정 가능한 슬롯 없음
    """
    entry_node_id = 6 * PARKING_COLS + 3

    available_slots = (
        db.query(ParkingSlot)
        .filter(
            ParkingSlot.status == "available",
            ParkingSlot.apriltag_id.isnot(None),
        )
        .with_for_update()
        .all()
    )

    best_slot = None
    best_path = None
    min_cost = float("inf")

    for slot in available_slots:
        try:
            path, t_confirmed = find_path_without_conflict(
                G, r, robot_code, entry_node_id, slot.apriltag_id, t_start, speed
            )
        except Exception:
            continue

        # 출발 지연(t_confirmed)을 우선 최소화, 경로 길이를 보조 기준으로 사용
        cost = t_confirmed * 10 + len(path)
        if cost < min_cost:
            min_cost = cost
            best_slot = slot
            best_path = path

    if best_slot is None:
        raise RuntimeError("배정 가능한 슬롯이 없습니다.")

    return best_slot, best_path