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

    def assign_best_slot(self, license_plate: str):
        """최적 슬롯 배정 + 경로 생성 (graph + reservation 연동)"""
        # 1. 현재 그래프 가져오기
        graph = self.graph_builder.get_graph()

        # 2. 빈 슬롯 조회
        available_slots = self.db.query(ParkingSlot).filter(
            ParkingSlot.status == "available"
        ).all()

        best_slot = None
        best_path = None
        min_cost = float('inf')

        for slot in available_slots:
            # 3. Entry → Slot 최단 경로 탐색
            path = self.pathfinder.find_path(graph, start="entry", end=slot.slot_code)

            if not path:
                continue

            # 4. 충돌 체크 (reservation service)
            conflict_time = self.reservation_service.conflict_end_time(path)

            cost = len(path) + conflict_time * 10  # 경로 길이 + 충돌 페널티

            if cost < min_cost:
                min_cost = cost
                best_slot = slot
                best_path = path

        if not best_slot:
            raise Exception("배정 가능한 슬롯이 없습니다.")

        return best_slot, best_path