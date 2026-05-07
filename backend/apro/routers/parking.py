from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from database import get_db
from models.parking_record import ParkingRecord
from schemas.parking import ParkingEntryRequest, ParkingResponse
from services.path_service import ENTRY_NODE, plan_entry_tasks, select_best_robot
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
        robot = select_best_robot(db=db, G=G, r=r, target_node=ENTRY_NODE)
        slot, path = assign_best_slot(db=db, G=G, r=r, robot_code=robot.robot_code)
    except RuntimeError as e:
        raise HTTPException(status_code=400, detail=str(e))

    record = ParkingRecord(
        license_plate=body.license_plate,
        slot_id=slot.id,
        entry_status="confirmed",
        parking_status="assigned",
    )
    db.add(record)
    db.flush()

    plan_entry_tasks(db=db, G=G, r=r, robot=robot,
                     entry_to_slot_path=path, record_id=record.id)

    slot.status = "reserved"
    db.commit()
    db.refresh(record)

    return {
        "id": record.id,
        "license_plate": record.license_plate,
        "entry_status": record.entry_status,
        "parking_status": record.parking_status,
        "slot_code": slot.slot_code,
        "entry_time": record.entry_time,
        "slot_id": record.slot_id,
    }