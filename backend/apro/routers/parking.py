from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from database import get_db
from models.parking_record import ParkingRecord
from schemas.parking import ParkingEntryRequest, ParkingResponse
from services.slot_assignment import assign_best_slot

router = APIRouter(prefix="/parking", tags=["parking"])


@router.post("/entry", response_model=ParkingResponse)
def entry_parking(
    request: Request,
    body: ParkingEntryRequest,
    db: Session = Depends(get_db),
):
    """입차 요청"""
    G = request.app.state.graph
    r = request.app.state.redis

    try:
        slot, path = assign_best_slot(
            db=db,
            G=G,
            r=r,
            robot_code="ROBOT-A",  # TODO: 실제 로봇 선택 로직 추가
        )
    except RuntimeError as e:
        raise HTTPException(status_code=400, detail=str(e))

    record = ParkingRecord(
        license_plate=body.license_plate,
        slot_id=slot.id,
        entry_status="confirmed",
        parking_status="assigned",
    )
    db.add(record)
    slot.status = "reserved"
    db.commit()
    db.refresh(record)

    return record