from sqlalchemy import Column, Integer, String, Enum, ForeignKey
from sqlalchemy.orm import relationship
from models.base import Base


class Robot(Base):
    __tablename__ = "robot"

    id = Column(Integer, primary_key=True, autoincrement=True)
    robot_code = Column(String(50), unique=True, nullable=False)
    status = Column(
        Enum(
            "idle", "moving", "moving_done",
            "lifting", "lifting_done",
            "lowering", "lowering_done",
            "estop",
            # offline: 브로커-로봇 연결이 끊겼을 때(LWT 트리거) 설정되는 상태.
            # connection 토픽의 connected=false 메시지 수신 시 진입한다.
            "offline",
            name="robot_status"
        ),
        default="idle",
        nullable=False,
    )

    # 로봇이 현재 위치한 노드의 apriltag_id.
    # move 태스크(destination != standby) 완료 시 해당 경로의 마지막 apriltag_id 로 갱신된다.
    # 다음 job 배정 시 경로 계산의 출발 노드로 사용한다.
    current_node_id = Column(Integer, ForeignKey("apriltag.id"), nullable=True)

    # 페어 로봇 id (자기참조 FK).
    # 로봇은 항상 2대가 고정 페어로 동작하므로, 짝이 되는 robot.id 를 가리킨다.
    # unique=True 로 "한 로봇은 최대 한 짝만" 보장하며, 양쪽 모두 서로를 가리키도록
    # 시드/마이그레이션 단계에서 채워야 한다. (A.pair_id=B, B.pair_id=A)
    pair_id = Column(Integer, ForeignKey("robot.id"), unique=True, nullable=True)

    # 페어 내 역할.
    # leader  : 서버로부터 태스크를 직접 수신하고 follower 에게 속도값을 전달한다.
    #           태스크 할당 후보 쿼리(get_idle_robots) 에서 이 값으로 필터링한다.
    # follower: 리더가 보내는 속도 명령으로만 움직이므로 서버 태스크 후보에서 제외된다.
    # 컬럼명은 SQL 예약어 ROLE 충돌을 피하기 위해 robot_role 로 둔다.
    # 단독 로봇(pair_id=NULL) 도 기본값 leader 로 두어 자연스럽게 후보에 포함되게 한다.
    robot_role = Column(
        Enum("leader", "follower", name="robot_role"),
        default="leader",
        # server_default 는 DB 레벨 DEFAULT 절을 생성한다.
        # raw SQL INSERT(예: seed.py) 가 컬럼을 생략해도 NULL 제약을 피하기 위함.
        # Python default 만 두면 ORM 인스턴스 생성 시에만 채워져, create_all() 로
        # 만든 신규 환경의 raw INSERT 가 NotNullViolation 으로 실패한다.
        server_default="leader",
        nullable=False,
    )

    # 페어 로봇 ORM relationship.
    # robot.pair 로 짝 로봇 객체를 바로 조회할 수 있게 한다.
    # 자기참조이므로 remote_side 로 "이 관계의 반대편 쪽 컬럼"을 명시해야 한다.
    # uselist=False: 1:1 관계임을 SQLAlchemy 에 알린다.
    pair = relationship(
        "Robot",
        remote_side=[id],
        uselist=False,
        foreign_keys=[pair_id],
        post_update=True,  # A↔B 상호 참조 시 INSERT/UPDATE 순환 문제 방지
    )