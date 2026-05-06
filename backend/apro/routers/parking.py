from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from schemas.parking import ParkingEntryRequest, ParkingResponse
from database import get_db
from models.parking_record import ParkingRecord
from models.parking_slot import ParkingSlot
from services.slot_assignment import SlotAssignmentService
from graph.builder import GraphBuilder
from services.reservation import ReservationService

router = APIRouter(prefix="/parking", tags=["parking"])

@router.post("/entry", response_model=ParkingResponse)
def entry_parking(
    request: ParkingEntryRequest,
    db: Session = Depends(get_db),
    graph_builder: GraphBuilder = Depends(lambda: GraphBuilder()),
    reservation_service: ReservationService = Depends(lambda: ReservationService(db))
):
    """입차 요청"""
    slot_service = SlotAssignmentService(db, graph_builder, reservation_service)

    try:
        slot, path = slot_service.assign_best_slot(
            license_plate=request.license_plate,
            robot_id="ROBOT-A"   # TODO: 실제 robot_id 전달 로직 추가
        )
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

    record = ParkingRecord(
        license_plate=request.license_plate,
        slot_id=slot.id,
        entry_status="confirmed",
        parking_status="assigned"
    )
    db.add(record)
    db.commit()
    db.refresh(record)

    slot.status = "reserved"
    db.commit()

    return record