from sqlalchemy.orm import Session
from models.parking_slot import ParkingSlot
from graph.builder import GraphBuilder
from graph.pathfinder import PathFinder
from services.reservation import ReservationService

class SlotAssignmentService:
    def __init__(self, db: Session, graph_builder: GraphBuilder, reservation_service: ReservationService):
        self.db = db
        self.graph_builder = graph_builder
        self.reservation_service = reservation_service
        self.pathfinder = PathFinder()

    def assign_best_slot(self, license_plate: str, robot_id: str, t_start: float = 0.0):
        """최적 슬롯 배정 + 경로 생성"""
        graph = self.graph_builder.get_graph()

        # Entry 노드 ID (builder.py에서 정의한 Entry 노드 ID)
        # PARKING_COLS = 7 기준으로 entry = 6*7 + 3 = 45
        entry_node_id = 6 * 7 + 3

        available_slots = self.db.query(ParkingSlot).filter(
            ParkingSlot.status == "available"
        ).all()

        best_slot = None
        best_path = None
        min_cost = float('inf')

        for slot in available_slots:
            try:
                # pathfinder.find_path는 정수 AprilTag ID를 받음
                node_ids = self.pathfinder.find_path(graph, start=entry_node_id, end=slot.apriltag_id)
            except Exception:
                continue

            serialized_path = self.pathfinder.serialize_path(graph, node_ids)

            # reservation.conflict_end_time 호출 (robot_id 필수)
            conflict_time = self.reservation_service.conflict_end_time(
                r=None,  # reservation_service 내부에서 redis 사용
                node_id=slot.apriltag_id,
                robot_id=robot_id,
                t_start=t_start,
                t_end=t_start + len(node_ids) * 5.0  # 임시 속도 계산
            ) or 0.0

            cost = len(node_ids) + conflict_time * 10

            if cost < min_cost:
                min_cost = cost
                best_slot = slot
                best_path = serialized_path

        if not best_slot:
            raise Exception("배정 가능한 슬롯이 없습니다.")

        return best_slot, best_path