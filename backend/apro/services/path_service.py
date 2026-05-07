import networkx as nx
import redis as redis_lib
from sqlalchemy.orm import Session

from graph.builder import PARKING_COLS
from graph.pathfinder import find_path_without_conflict
from models.robot import Robot
from models.robot_task import RobotTask

ENTRY_NODE   = 6 * PARKING_COLS + 3
STANDBY_NODE = 6 * PARKING_COLS + 4  # STANDBY_TOP (기본 대기 위치)
EXIT_NODE    = 6 * PARKING_COLS + 6

def plan_entry_tasks(
    db: Session,
    G: nx.Graph,
    r: redis_lib.Redis,
    robot: Robot,
    entry_to_slot_path: list[dict],
    record_id: int,
    t_start: float = 0.0,
    speed: float = 60.0,
) -> list[RobotTask]:
    """
    입차 이벤트용 robot_task 4개를 생성하고 DB에 저장한다.
    [move→entry, lift, move→slot, lower]
    """
    current_node = _get_robot_current_node(db, robot)
    current_to_entry_path, _ = find_path_without_conflict(
        G, r, robot.robot_code, current_node, ENTRY_NODE, t_start, speed
    )

    tasks = [
        RobotTask(robot_id=robot.id, record_id=record_id,
                  task_type="move", destination="entry", seq=1,
                  path=current_to_entry_path),
        RobotTask(robot_id=robot.id, record_id=record_id,
                  task_type="lift", seq=2),
        RobotTask(robot_id=robot.id, record_id=record_id,
                  task_type="move", destination="slot", seq=3,
                  path=entry_to_slot_path),
        RobotTask(robot_id=robot.id, record_id=record_id,
                  task_type="lower", seq=4),
    ]

    db.add_all(tasks)
    return tasks
