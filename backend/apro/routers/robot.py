"""로봇 조회·제어 REST API 라우터 (명세 3-1 ~ 3-4).

엔드포인트 prefix 는 명세 규칙대로 /api/v1 로 시작한다.
"""
import logging
from typing import Optional

import aiomqtt
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session

from database import get_db
from models.emergency_log import EmergencyLog
from models.robot import Robot
from models.robot_location_log import RobotLocationLog
from services.auth import require_admin
from models.robot_task import RobotTask
from mqtt.publisher import publish_instant_action
from schemas.enums import RobotStatus
from models.robot_status_log import RobotStatusLog
from schemas.robot import (
    CurrentTask,
    EstopRequest,
    EstopResponse,
    LastLocation,
    ResumeResponse,
    RobotDetailResponse,
    RobotHistoryItem,
    RobotHistoryResponse,
    RobotItem,
    RobotListResponse,
)
from services.events import emit_robot_status_changed_async
from services.status_log import insert_status_log
from datetime import datetime, timezone
from sqlalchemy.sql import func
from vda5050.instant_action import build_estop_payload, build_resume_payload
from vda5050.order_builder import next_header_id

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/robots", tags=["robots"])


@router.get(
    "",
    response_model=RobotListResponse,
    dependencies=[Depends(require_admin)],
)
def list_robots(
    # status 쿼리 파라미터.
    # 타입을 RobotStatus(Literal) 로 두면 FastAPI 가 enum 검증을 자동 수행해
    # 유효하지 않은 값은 422 로 거절된다.
    status: Optional[RobotStatus] = Query(
        None,
        description="로봇 상태 필터 (idle | moving | moving_done | lifting | lifting_done | lowering | lowering_done | estop | offline)",
    ),
    db: Session = Depends(get_db),
):
    """전체 로봇 상태 목록

    현재 등록된 로봇들의 목록과 각각의 상태 정보를 조회
    """
    query = db.query(Robot)
    if status:
        # 정확 일치 필터
        query = query.filter(Robot.status == status)

    robots = query.order_by(Robot.id.asc()).all()

    return RobotListResponse(
        items=[
            RobotItem(
                robot_id=r.id,
                robot_code=r.robot_code,
                status=r.status,
                # pair_id 만 노출. robot_code 는 추가 조회가 필요해 목록에서는 생략.
                pair_robot_id=r.pair_id,
            )
            for r in robots
        ]
    )


@router.get(
    "/{robot_id}",
    response_model=RobotDetailResponse,
    dependencies=[Depends(require_admin)],
)
def get_robot(robot_id: int, db: Session = Depends(get_db)):
    """로봇 상세 조회
    
    특정 로봇의 현재 상태, 수행 중인 태스크 및 마지막 보고된 위치 정보를 조회
    """
    # 1) 로봇 존재 여부 확인. 없으면 404.
    robot = db.query(Robot).filter(Robot.id == robot_id).first()
    if not robot:
        raise HTTPException(status_code=404, detail="해당 ID의 로봇을 찾을 수 없습니다.")

    # 2) 진행 중인 태스크 조회.
    # 디스패처 정책상 동시에 in_progress 가 2건 이상이 되는 일은 없지만,
    # 방어적으로 가장 최근 id 1건만 사용한다.
    in_progress_task = (
        db.query(RobotTask)
        .filter(
            RobotTask.robot_id == robot.id,
            RobotTask.status == "in_progress",
        )
        .order_by(RobotTask.id.desc())
        .first()
    )

    if in_progress_task:
        current_task = CurrentTask(
            task_id=in_progress_task.id,
            task_type=in_progress_task.task_type,
            destination=in_progress_task.destination,
            seq=in_progress_task.seq,
            status=in_progress_task.status,
        )
    else:
        # 명세상 진행 중인 태스크가 없을 때는 빈 객체 {} 를 그대로 반환.
        current_task = {}

    # 3) 마지막 보고된 위치.
    # robot_location_log 는 (time, robot_id) hypertable 이고
    # ix_robot_location_log_robot_time 인덱스 덕분에 단일 로봇의 최신 1건 조회가 빠르다.
    latest_loc = (
        db.query(RobotLocationLog)
        .filter(RobotLocationLog.robot_id == robot.id)
        .order_by(RobotLocationLog.time.desc())
        .first()
    )
    last_location = (
        LastLocation(
            pos_x=latest_loc.pos_x,
            pos_y=latest_loc.pos_y,
            heading=latest_loc.heading,
            time=latest_loc.time,
        )
        if latest_loc
        else None
    )

    # 4) 페어 로봇 정보.
    # ORM relationship (robot.pair) 을 그대로 사용하면 lazy-load 가 1회 발생한다.
    # 페어 미설정(pair_id NULL) 인 경우 두 필드 모두 None 으로 응답.
    pair = robot.pair
    pair_robot_id = pair.id if pair else None
    pair_robot_code = pair.robot_code if pair else None

    return RobotDetailResponse(
        robot_id=robot.id,
        robot_code=robot.robot_code,
        status=robot.status,
        current_task=current_task,
        last_location=last_location,
        pair_robot_id=pair_robot_id,
        pair_robot_code=pair_robot_code,
    )


# ── 긴급 정지 (E-stop) ────────────────────────────────────────────────────

@router.post(
    "/{robot_id}/estop",
    response_model=EstopResponse,
    dependencies=[Depends(require_admin)],
)
async def estop_robot(
    robot_id: int,
    request: Request,
    # 명세상 reason 은 선택값이라 body 자체가 없어도 받을 수 있도록 기본값을 둔다.
    # FastAPI 는 body 가 비어 있으면 EstopRequest() 기본 인스턴스를 생성한다.
    body: EstopRequest = EstopRequest(),
    db: Session = Depends(get_db),
):
    """로봇에게 즉시 정지 명령을 전송하고, 진행 중인 모든 작업을 취소한다.

    처리 순서:
      1) 로봇 존재 여부 확인 (없으면 404).
      2) emergency_log INSERT — 정지 사유(manual_stop) 와 진행 중 task_id 를 기록.
      3) robot.status 를 "estop" 으로 갱신.
      4) VDA5050 instantAction(startPause) 메시지를 MQTT 로 발행.
      5) WebSocket(robot:{id}:status) 으로 상태 변경을 브로드캐스트.

    MQTT 브로커 연결이 끊겨 있으면 503 으로 응답한다 — DB 상태는 갱신되지만
    로봇이 명령을 받지 못한 채 상태만 estop 으로 바뀌는 것을 막기 위해
    트랜잭션을 롤백한다.
    """
    # ── 1) 로봇 조회 ──────────────────────────────────────────────────────────
    robot = db.query(Robot).filter(Robot.id == robot_id).first()
    if not robot:
        raise HTTPException(status_code=404, detail="해당 ID의 로봇을 찾을 수 없습니다.")

    # ── 2) MQTT 연결 확인 (DB 쓰기 전에 미리 점검) ────────────────────────────
    # 연결 끊김 상태에서 DB 만 갱신하면 로봇은 계속 움직이고 서버는 estop 으로 오인하게 된다.
    # 따라서 발행 가능 여부를 먼저 확인하고, 불가능하면 즉시 503 으로 거절한다.
    mqtt_client: Optional[aiomqtt.Client] = request.app.state.mqtt
    if mqtt_client is None:
        logger.error("[estop] MQTT 연결 없음 | robot_id=%d", robot_id)
        raise HTTPException(status_code=503, detail="MQTT 브로커 연결이 끊겨 있습니다.")

    # ── 3) 진행 중 태스크 조회 (emergency_log.task_id 채우기용) ───────────────
    # task_id 는 nullable 이라 진행 중 태스크가 없으면 None 으로 둔다.
    in_progress_task = (
        db.query(RobotTask)
        .filter(
            RobotTask.robot_id == robot.id,
            RobotTask.status == "in_progress",
        )
        .order_by(RobotTask.id.desc())
        .first()
    )

    # ── 4) emergency_log INSERT + robot.status 갱신 ───────────────────────────
    # 두 변경은 같은 트랜잭션에서 commit 한다. MQTT 발행 실패 시 함께 롤백한다.
    reason = body.reason or "manual_stop"
    emergency = EmergencyLog(
        robot_id=robot.id,
        task_id=in_progress_task.id if in_progress_task else None,
        reason=reason,
        description="REST API 수동 E-stop 요청",
    )
    db.add(emergency)
    robot.status = "estop"

    # 상태 변경을 시계열 로그에도 적재.
    insert_status_log(
        db,
        robot_id=robot.id,
        status="estop",
        task_id=in_progress_task.id if in_progress_task else None,
        at=datetime.now(timezone.utc),
    )

    try:
        db.flush()  # emergency.id 를 확보 (로그용)
    except Exception:
        db.rollback()
        logger.exception("[estop] DB flush 실패 | robot_id=%d", robot_id)
        raise HTTPException(status_code=500, detail="긴급 정지 처리 중 오류가 발생했습니다.")

    # ── 5) VDA5050 instantAction(startPause) 발행 ─────────────────────────────
    # header_id 는 로봇별로 단조 증가. dispatcher / state_handler 와 동일한 방식.
    header_ids: dict = request.app.state.header_ids
    new_hid = next_header_id(header_ids.get(robot.robot_code, -1))
    header_ids[robot.robot_code] = new_hid

    payload = build_estop_payload(serial_number=robot.robot_code, header_id=new_hid)

    try:
        await publish_instant_action(mqtt_client, robot.robot_code, payload)
    except aiomqtt.MqttError as e:
        # 발행 실패 → DB 변경도 되돌려서 외부 상태와 일치시킨다.
        db.rollback()
        logger.error("[estop] MQTT 발행 실패 | robot=%s error=%s", robot.robot_code, e)
        raise HTTPException(status_code=503, detail="MQTT 발행에 실패했습니다.")

    # ── 6) commit 및 WebSocket 브로드캐스트 ───────────────────────────────────
    db.commit()
    logger.info(
        "[estop] 성공 | robot=%s emergency_log_id=%d hid=%d",
        robot.robot_code, emergency.id, new_hid,
    )
    await emit_robot_status_changed_async(
        request.app,
        robot.id,
        "estop",
        in_progress_task.id if in_progress_task else None,
    )

    return EstopResponse(robot_id=robot.id, status="estop")


# ── 긴급 정지 해제 (Resume) ───────────────────────────────────────────────────

@router.post(
    "/{robot_id}/resume",
    response_model=ResumeResponse,
    dependencies=[Depends(require_admin)],
)
async def resume_robot(
    robot_id: int,
    request: Request,
    db: Session = Depends(get_db),
):
    """로봇의 긴급 정지(E-stop) 상태를 해제하고 기존 상태로 복구시킨다.

    처리 순서:
      1) 로봇 존재 여부 확인 (없으면 404).
      2) MQTT 연결 확인 (없으면 503).
      3) VDA5050 instantAction(stopPause) 메시지를 MQTT 로 발행.
      4) robot.status 를 "idle" 로 갱신.
      5) 미해결 manual_stop emergency_log 의 resolved_at 을 채워 닫는다.
         (state_handler 는 manual_stop 을 자동 해소하지 않으므로 resume 이 트리거)
      6) WebSocket 으로 상태 변경 브로드캐스트.

    명세 3-4 상 요청 바디는 빈 객체 {} 이므로 별도 Pydantic 모델을 받지 않는다.
    """
    # ── 1) 로봇 조회 ──────────────────────────────────────────────────────────
    robot = db.query(Robot).filter(Robot.id == robot_id).first()
    if not robot:
        raise HTTPException(status_code=404, detail="해당 ID의 로봇을 찾을 수 없습니다.")

    # ── 2) MQTT 연결 확인 ────────────────────────────────────────────────────
    mqtt_client: Optional[aiomqtt.Client] = request.app.state.mqtt
    if mqtt_client is None:
        logger.error("[resume] MQTT 연결 없음 | robot_id=%d", robot_id)
        raise HTTPException(status_code=503, detail="MQTT 브로커 연결이 끊겨 있습니다.")

    # ── 3) VDA5050 instantAction(stopPause) 발행 ─────────────────────────────
    # 발행을 먼저 시도하고 성공한 경우에만 DB 를 갱신해 split-brain 을 방지한다.
    header_ids: dict = request.app.state.header_ids
    new_hid = next_header_id(header_ids.get(robot.robot_code, -1))
    header_ids[robot.robot_code] = new_hid

    payload = build_resume_payload(serial_number=robot.robot_code, header_id=new_hid)

    try:
        await publish_instant_action(mqtt_client, robot.robot_code, payload)
    except aiomqtt.MqttError as e:
        logger.error("[resume] MQTT 발행 실패 | robot=%s error=%s", robot.robot_code, e)
        raise HTTPException(status_code=503, detail="MQTT 발행에 실패했습니다.")

    # ── 4) robot.status 를 idle 로 복구 ───────────────────────────────────────
    # 명세 3-4 응답은 항상 "idle". 로봇은 곧이어 state 토픽으로 실제 상태를 다시 보고하므로,
    # 그 시점에 state_handler 가 정확한 값으로 덮어쓴다.
    robot.status = "idle"

    # 상태 변경을 시계열 로그에도 적재.
    insert_status_log(
        db,
        robot_id=robot.id,
        status="idle",
        task_id=None,
        at=datetime.now(timezone.utc),
    )

    # ── 5) 미해결 manual_stop emergency_log 닫기 ─────────────────────────────
    # state_handler 의 자동 해소 로직은 manual_stop 을 일부러 제외한다 (커밋 2bfa42c).
    # resume API 가 해제 트리거이므로 여기서 resolved_at 을 채운다.
    # 동일 로봇에 동시 manual_stop 이 여럿 쌓일 수 있어 bulk UPDATE 로 일괄 처리한다.
    db.query(EmergencyLog).filter(
        EmergencyLog.robot_id == robot.id,
        EmergencyLog.reason == "manual_stop",
        EmergencyLog.resolved_at.is_(None),
    ).update({EmergencyLog.resolved_at: func.now()}, synchronize_session=False)

    try:
        db.commit()
    except Exception:
        db.rollback()
        logger.exception("[resume] DB commit 실패 | robot_id=%d", robot_id)
        raise HTTPException(status_code=500, detail="긴급 정지 해제 처리 중 오류가 발생했습니다.")

    logger.info("[resume] 성공 | robot=%s hid=%d", robot.robot_code, new_hid)

    # ── 6) WebSocket 브로드캐스트 ────────────────────────────────────────────
    await emit_robot_status_changed_async(request.app, robot.id, "idle", None)

    return ResumeResponse(robot_id=robot.id, status="idle")


# ── 상태 이력 조회 ────────────────────────────────────────────────────────────

@router.get(
    "/{robot_id}/history",
    response_model=RobotHistoryResponse,
    dependencies=[Depends(require_admin)],
)
def get_robot_history(
    robot_id: int,
    from_: Optional[datetime] = Query(None, alias="from", description="시작 시각 (ISO 8601)"),
    to: Optional[datetime] = Query(None, description="종료 시각 (ISO 8601)"),
    limit: int = Query(100, ge=1, le=1000, description="최대 반환 건수"),
    db: Session = Depends(get_db),
):
    """로봇 상태 시계열 이력 조회.

    robot_status_log 의 row 를 시간순(오래된 것부터) 으로 반환한다.
    프론트는 필요 시 역순 정렬 후 타임라인에 표시한다.
    """
    if not db.query(Robot.id).filter(Robot.id == robot_id).first():
        raise HTTPException(status_code=404, detail="해당 ID의 로봇을 찾을 수 없습니다.")

    query = db.query(RobotStatusLog).filter(RobotStatusLog.robot_id == robot_id)
    if from_:
        query = query.filter(RobotStatusLog.time >= from_)
    if to:
        query = query.filter(RobotStatusLog.time <= to)

    rows = query.order_by(RobotStatusLog.time.asc()).limit(limit).all()

    items = [
        RobotHistoryItem(
            time=r.time,
            status=r.status,
            task_id=r.task_id,
        )
        for r in rows
    ]
    return RobotHistoryResponse(robot_id=robot_id, items=items)
