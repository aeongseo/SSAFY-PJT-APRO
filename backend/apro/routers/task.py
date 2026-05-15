"""태스크 조회·취소 REST API 라우터

"""
import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from database import get_db
from models.robot import Robot
from models.robot_task import RobotTask
from schemas.enums import TaskStatus
from schemas.task import (
    PathPoint,
    TaskCancelResponse,
    TaskDetailResponse,
    TaskItem,
    TaskListResponse,
)
from services.auth import require_admin

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/tasks", tags=["tasks"])


@router.get(
    "",
    response_model=TaskListResponse,
    dependencies=[Depends(require_admin)],
)
def list_tasks(
    # 특정 로봇의 태스크만 보고 싶을 때 사용한다. 미지정 시 전체 로봇 대상.
    robot_id: Optional[int] = Query(None, description="특정 로봇의 태스크만 필터링"),
    # status 는 TaskStatus(Literal) 로 받아 FastAPI 가 자동으로 enum 검증을 수행한다.
    # 유효하지 않은 값이 들어오면 422 로 거절된다.
    status: Optional[TaskStatus] = Query(
        None,
        description="태스크 상태 필터 (pending | in_progress | done | cancelled)",
    ),
    # 특정 주차 기록과 연관된 태스크 시퀀스(이동·리프트·이동·로워 등)를 한 번에 조회할 때 사용.
    record_id: Optional[int] = Query(None, description="특정 주차 기록과 연관된 태스크 필터"),
    db: Session = Depends(get_db),
):
    """전체 태스크 목록

    robot_id / status / record_id 의 조합 필터를 지원한다.
    정렬은 id ASC — 태스크 생성 순(=수행/예약 순)으로 노출해 운영자가
    "이 로봇/이 기록에 대해 어떤 작업이 어느 순서로 큐잉됐는지" 를 바로 확인한다.
    """
    query = db.query(RobotTask)

    # 필터는 모두 정확 일치(equal). None 이면 해당 조건 자체를 추가하지 않는다.
    if robot_id is not None:
        query = query.filter(RobotTask.robot_id == robot_id)
    if status is not None:
        query = query.filter(RobotTask.status == status)
    if record_id is not None:
        query = query.filter(RobotTask.record_id == record_id)

    tasks = query.order_by(RobotTask.id.asc()).all()

    return TaskListResponse(
        items=[
            TaskItem(
                task_id=t.id,
                robot_id=t.robot_id,
                record_id=t.record_id,
                task_type=t.task_type,
                seq=t.seq,
                # priority 컬럼이 현재 RobotTask 모델엔 없으므로 명세 호환을 위해 0 으로 고정 응답.
                # 추후 priority 필드가 도입되면 t.priority 로 교체한다.
                priority=0,
                status=t.status,
            )
            for t in tasks
        ]
    )


@router.get(
    "/{task_id}",
    response_model=TaskDetailResponse,
    dependencies=[Depends(require_admin)],
)
def get_task(task_id: int, db: Session = Depends(get_db)):
    """태스크 상세 조회

    특정 태스크의 진행 상태, 이동 경로(path), 시작/완료 시각을 반환한다.
    path 컬럼은 JSON 으로 직렬화된 dict 리스트({apriltag_id, pos_x, pos_y, ...})로
    저장돼 있으므로, 명세 4-2 의 path[] 포맷({pos_x, pos_y})에 맞춰 좌표만 추출한다.
    """
    # 1) 태스크 조회. 없으면 404.
    task = db.query(RobotTask).filter(RobotTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="해당 ID의 태스크를 찾을 수 없습니다.")

    # 2) path 변환.
    # robot_task.path 는 nullable + JSON 컬럼이다.
    # - lift / lower 태스크는 path 가 NULL → 응답에서도 None 으로 노출.
    # - move 태스크는 [{apriltag_id, pos_x, pos_y, ...}, ...] 형태. 필요한 좌표만 뽑는다.
    path_points: list[PathPoint] | None = None
    if task.path:
        path_points = [
            PathPoint(pos_x=p["pos_x"], pos_y=p["pos_y"])
            for p in task.path
        ]

    return TaskDetailResponse(
        task_id=task.id,
        robot_id=task.robot_id,
        task_type=task.task_type,
        status=task.status,
        destination=task.destination,
        path=path_points,
        started_at=task.started_at,
        completed_at=task.completed_at,
    )


@router.patch(
    "/{task_id}/cancel",
    response_model=TaskCancelResponse,
    dependencies=[Depends(require_admin)],
)
def cancel_task(task_id: int, db: Session = Depends(get_db)):
    """태스크 취소

    상태 전이 규칙:
      - pending          → cancelled  (자유롭게 취소 가능)
      - in_progress      → cancelled  (로봇이 estop 상태일 때만 허용, 그 외 409)
      - done / cancelled → 409        (이미 종결된 태스크는 다시 취소 불가)

    [설계 원칙: "서버 only cancel"]
    이 API 는 DB 상의 task.status 만 cancelled 로 갱신하고, 로봇에게는 별도의
    회수 명령(VDA5050 cancelOrder 등)을 보내지 않는다. 즉 "서버 측 추적 중단"
    의 의미이지 "로봇 물리 동작 중단" 이 아니다. 물리 정지가 필요한 경우엔
    estop API 를 먼저 호출해야 한다.

    이 분리가 안전한 이유:
      - in_progress 의 estop 가드가 split-brain 의 핵심 케이스를 막아준다.
      - pending 태스크에 대한 ack 가 뒤늦게 들어와도 state_handler 의
        _mark_task_in_progress() 는 status != "pending" 이면 조용히 무시하므로
        cancelled 태스크를 다시 in_progress 로 되돌리지 않는다.
      - 운영자가 출차 철회 등 의도적인 취소를 estop 강제 없이 빠르게 처리할 수 있다.

    [in_progress 의 estop 가드]
    로봇이 실제로 동작 중인 상태에서 DB 만 cancelled 로 바꾸면 split-brain 이 생긴다.
    estop 가 선행돼야만 취소를 허용해, "정지 → 취소" 운영 절차를 강제한다.
    """
    # 1) 태스크 조회. 없으면 404.
    task = db.query(RobotTask).filter(RobotTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="해당 ID의 태스크를 찾을 수 없습니다.")

    # 2) 상태 전이 가능 여부 검사.
    if task.status in ("done", "cancelled"):
        # 이미 종결된 태스크. 멱등성을 위해 cancelled 를 그대로 200 으로 돌려줄 수도 있지만,
        # done → cancelled 같은 의도치 않은 되돌림을 막기 위해 409 로 거절한다.
        raise HTTPException(
            status_code=409,
            detail=f"이미 종결된 태스크(status={task.status})는 취소할 수 없습니다.",
        )

    if task.status == "in_progress":
        # 진행 중 태스크는 로봇이 estop 상태일 때만 취소 허용.
        robot = db.query(Robot).filter(Robot.id == task.robot_id).first()
        # 태스크에 FK 가 걸려 있으므로 정상 흐름에선 robot 이 항상 존재한다.
        # 방어적으로 None 체크 후 409 로 거절한다.
        if robot is None or robot.status != "estop":
            raise HTTPException(
                status_code=409,
                detail="진행 중(in_progress)인 태스크는 로봇이 긴급정지(estop) 상태일 때만 취소 가능합니다.",
            )

    # 3) 상태 갱신 + commit.
    # started_at / completed_at 은 명세 4-3 의 응답에 포함되지 않으므로 손대지 않는다.
    task.status = "cancelled"
    try:
        db.commit()
    except Exception:
        db.rollback()
        logger.exception("[cancel_task] DB commit 실패 | task_id=%d", task_id)
        raise HTTPException(status_code=500, detail="태스크 취소 처리 중 오류가 발생했습니다.")

    logger.info("[cancel_task] 성공 | task_id=%d robot_id=%d", task.id, task.robot_id)

    return TaskCancelResponse(task_id=task.id, status="cancelled")
