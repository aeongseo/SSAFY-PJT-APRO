"""로봇 페어 무결성 검증 함수 단위 테스트.

대상: services.robot_service 의 페어 관련 헬퍼.
  - get_pair               : 짝 로봇 객체 반환
  - is_pair_mutual         : 양방향 매핑 여부
  - validate_all_pairs     : 깨진 페어 목록
  - log_pair_integrity_on_startup : 부팅 시 로깅

DB 의존성은 MagicMock 으로 끊고, 순수 함수 동작만 검증한다.
"""
from unittest.mock import MagicMock

from services.robot_service import (
    get_pair,
    is_pair_mutual,
    validate_all_pairs,
)


def _make_robot(id_: int, robot_code: str = "ROBOT-XX", pair_id=None, pair=None):
    """페어 검증 함수가 참조하는 속성만 가진 가짜 Robot 객체.

    SQLAlchemy 모델을 직접 인스턴스화하면 세션이 필요하므로 MagicMock 으로 대체한다.
    pair 속성은 ORM relationship 을 흉내내며, 호출 측에서 명시적으로 채워준다.
    """
    robot = MagicMock()
    robot.id = id_
    robot.robot_code = robot_code
    robot.pair_id = pair_id
    robot.pair = pair
    return robot


# ── get_pair ────────────────────────────────────────────────────────────────


def test_get_pair_returns_relationship_value():
    """robot.pair 속성을 그대로 반환한다."""
    partner = _make_robot(2)
    robot = _make_robot(1, pair_id=2, pair=partner)

    assert get_pair(robot) is partner


def test_get_pair_returns_none_when_unpaired():
    """페어 미설정 로봇은 None 을 반환한다."""
    robot = _make_robot(1, pair_id=None, pair=None)

    assert get_pair(robot) is None


# ── is_pair_mutual ──────────────────────────────────────────────────────────


def test_is_pair_mutual_true_when_both_sides_match():
    """A.pair=B 이고 B.pair_id=A.id 면 True."""
    # 양방향 매핑: A(id=1) ↔ B(id=2)
    robot_b = _make_robot(2, pair_id=1)
    robot_a = _make_robot(1, pair_id=2, pair=robot_b)

    assert is_pair_mutual(robot_a) is True


def test_is_pair_mutual_false_when_partner_points_elsewhere():
    """A 는 B 를 가리키지만 B 가 다른 로봇(또는 NULL) 을 가리키면 False."""
    # B 는 A(id=1) 가 아닌 C(id=99) 를 가리키는 깨진 매핑.
    robot_b = _make_robot(2, pair_id=99)
    robot_a = _make_robot(1, pair_id=2, pair=robot_b)

    assert is_pair_mutual(robot_a) is False


def test_is_pair_mutual_false_when_no_pair():
    """robot.pair 가 None 이면 False (페어 미설정도 '양방향 매핑' 은 아님)."""
    robot = _make_robot(1, pair_id=None, pair=None)

    assert is_pair_mutual(robot) is False


# ── validate_all_pairs ──────────────────────────────────────────────────────


def test_validate_all_pairs_returns_empty_when_all_mutual():
    """모든 로봇이 정상 페어이거나 미설정이면 빈 리스트."""
    robot_b = _make_robot(2, pair_id=1)
    robot_a = _make_robot(1, pair_id=2, pair=robot_b)
    robot_b.pair = robot_a  # 양방향 매핑 완성
    robot_c = _make_robot(3, pair_id=None, pair=None)  # 미설정은 정상 취급

    db = MagicMock()
    db.query.return_value.all.return_value = [robot_a, robot_b, robot_c]

    assert validate_all_pairs(db) == []


def test_validate_all_pairs_detects_one_way_mapping():
    """편측 매핑 (A→B 인데 B→다른 곳) 인 로봇만 깨진 것으로 반환한다."""
    # A(id=1) 는 B(id=2) 를 가리키지만 B 는 C(id=99) 를 가리킴 → A 가 깨짐.
    robot_b = _make_robot(2, robot_code="ROBOT-02", pair_id=99)
    robot_a = _make_robot(1, robot_code="ROBOT-01", pair_id=2, pair=robot_b)

    db = MagicMock()
    db.query.return_value.all.return_value = [robot_a, robot_b]

    broken = validate_all_pairs(db)

    # B 도 깨졌지만 (id=99 가 존재하지 않으므로) 이 테스트에서는 pair=None 이므로
    # is_pair_mutual 이 False → B 도 broken 에 포함된다.
    broken_ids = {r.id for r in broken}
    assert 1 in broken_ids  # A 는 확실히 포함되어야 함


def test_validate_all_pairs_skips_null_pair_id():
    """pair_id NULL 로봇은 '미설정' 으로 간주하고 broken 에서 제외한다."""
    robot = _make_robot(1, pair_id=None, pair=None)

    db = MagicMock()
    db.query.return_value.all.return_value = [robot]

    assert validate_all_pairs(db) == []
