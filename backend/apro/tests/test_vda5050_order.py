"""
VDA5050 order 직렬화 단위 테스트.

테스트 대상:
  - order_builder.build_nodes()
  - order_builder.build_edges()
  - order_builder.build_nodes_and_edges()
  - order_builder.new_order_id()
  - order_builder.next_header_id()
  - schemas.build_order()
  - schemas.VDA5050Order.to_mqtt_payload()
"""

import json
import re

import pytest
from pydantic import ValidationError

from vda5050.order_builder import (
    build_edges,
    build_nodes,
    build_nodes_and_edges,
    new_order_id,
    next_header_id,
)
from vda5050.schemas import VDA5050Order, build_order


# ── 공통 픽스처 ──────────────────────────────────────────────────────────────

@pytest.fixture
def path_single():
    """노드 1개짜리 경로 (정차 지점만 있고 이동 없음)."""
    return [{"apriltag_id": 5, "pos_x": 1.0, "pos_y": 2.0}]


@pytest.fixture
def path_two():
    """노드 2개짜리 경로 (엣지 1개)."""
    return [
        {"apriltag_id": 3, "pos_x": 0.0, "pos_y": 0.0},
        {"apriltag_id": 7, "pos_x": 3.0, "pos_y": 4.0},
    ]


@pytest.fixture
def path_three():
    """노드 3개짜리 경로 (엣지 2개). (0,0)→(5,0)→(5,3): 첫 번째 엣지 후 90° 회전."""
    return [
        {"apriltag_id": 1,  "pos_x": 0.0, "pos_y": 0.0},
        {"apriltag_id": 42, "pos_x": 5.0, "pos_y": 0.0},
        {"apriltag_id": 99, "pos_x": 5.0, "pos_y": 3.0},
    ]


@pytest.fixture
def path_straight():
    """노드 3개짜리 직선 경로 (엣지 2개). 회전 없음 — forward 액션이 삽입되지 않는다."""
    return [
        {"apriltag_id": 1,  "pos_x": 0.0, "pos_y": 0.0},
        {"apriltag_id": 42, "pos_x": 5.0, "pos_y": 0.0},
        {"apriltag_id": 99, "pos_x": 10.0, "pos_y": 0.0},
    ]


# ── build_nodes ───────────────────────────────────────────────────────────────

class TestBuildNodes:
    def test_single_node(self, path_single):
        """노드 1개 경로는 node 1개를 반환한다."""
        nodes = build_nodes(path_single)

        assert len(nodes) == 1
        assert nodes[0]["nodeId"] == "5"
        assert nodes[0]["sequenceId"] == 1
        assert nodes[0]["released"] is True
        assert nodes[0]["nodePosition"]["x"] == 1.0
        assert nodes[0]["nodePosition"]["y"] == 2.0
        assert nodes[0]["nodePosition"]["mapId"] == "apro_map"
        assert nodes[0]["actions"] == []

    def test_sequence_ids_are_odd(self, path_three):
        """노드 sequenceId는 1, 3, 5, ... 홀수여야 한다."""
        nodes = build_nodes(path_three)

        seq_ids = [n["sequenceId"] for n in nodes]
        assert seq_ids == [1, 3, 5]
        assert all(s % 2 == 1 for s in seq_ids)

    def test_node_ids_are_strings(self, path_three):
        """nodeId는 AprilTag 정수를 문자열로 변환한 값이어야 한다."""
        nodes = build_nodes(path_three)

        assert nodes[0]["nodeId"] == "1"
        assert nodes[1]["nodeId"] == "42"
        assert nodes[2]["nodeId"] == "99"

    def test_position_mapped_correctly(self, path_two):
        """pos_x/pos_y가 nodePosition의 x/y로 올바르게 매핑된다."""
        nodes = build_nodes(path_two)

        assert nodes[0]["nodePosition"]["x"] == 0.0
        assert nodes[0]["nodePosition"]["y"] == 0.0
        assert nodes[1]["nodePosition"]["x"] == 3.0
        assert nodes[1]["nodePosition"]["y"] == 4.0

    def test_theta_is_none(self, path_two):
        """MVP에서는 방향각을 지정하지 않으므로 theta는 None이어야 한다."""
        nodes = build_nodes(path_two)

        assert all(n["nodePosition"]["theta"] is None for n in nodes)

    def test_empty_path_returns_empty_list(self):
        """빈 경로는 빈 리스트를 반환한다."""
        assert build_nodes([]) == []


# ── build_edges ───────────────────────────────────────────────────────────────

class TestBuildEdges:
    def test_single_node_returns_no_edges(self, path_single):
        """노드가 1개이면 엣지가 없다."""
        assert build_edges(path_single) == []

    def test_two_nodes_produce_one_edge(self, path_two):
        """노드 2개는 엣지 1개를 만든다."""
        edges = build_edges(path_two)

        assert len(edges) == 1
        assert edges[0]["edgeId"] == "3_7"
        assert edges[0]["startNodeId"] == "3"
        assert edges[0]["endNodeId"] == "7"
        assert edges[0]["sequenceId"] == 2
        assert edges[0]["released"] is True
        assert edges[0]["maxSpeed"] is None

    def test_three_nodes_produce_two_edges(self, path_three):
        """노드 3개는 엣지 2개를 만든다."""
        edges = build_edges(path_three)

        assert len(edges) == 2
        assert edges[0]["edgeId"] == "1_42"
        assert edges[1]["edgeId"] == "42_99"

    def test_sequence_ids_are_even(self, path_three):
        """엣지 sequenceId는 2, 4, 6, ... 짝수여야 한다."""
        edges = build_edges(path_three)

        seq_ids = [e["sequenceId"] for e in edges]
        assert seq_ids == [2, 4]
        assert all(s % 2 == 0 for s in seq_ids)

    def test_empty_path_returns_empty_list(self):
        """빈 경로는 빈 리스트를 반환한다."""
        assert build_edges([]) == []

    # ── setMotionMode 액션 검증 ───────────────────────────────────────────────

    def test_first_edge_has_reverse_action(self, path_three):
        """첫 번째 엣지에는 항상 setMotionMode: reverse 액션이 포함된다."""
        edges = build_edges(path_three)

        actions = edges[0]["actions"]
        assert len(actions) == 1
        assert actions[0]["actionType"] == "setMotionMode"
        assert actions[0]["blockingType"] == "HARD"
        assert actions[0]["actionParameters"] == [{"key": "mode", "value": "reverse"}]

    def test_action_id_is_uuid_v4(self, path_two):
        """setMotionMode 액션의 actionId는 UUID v4 형식이어야 한다."""
        import re
        UUID4 = re.compile(
            r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$"
        )
        edges = build_edges(path_two)
        action_id = edges[0]["actions"][0]["actionId"]
        assert UUID4.match(action_id), f"UUID v4 형식이 아닙니다: {action_id}"

    def test_forward_action_inserted_after_first_turn(self, path_three):
        """
        path_three: (0,0)→(5,0)→(5,3) — 첫 번째 엣지 끝에서 90° 회전.
        따라서 forward 액션은 두 번째 엣지(edge[1])에 삽입된다.
        """
        edges = build_edges(path_three)

        # 두 번째 엣지에 forward 액션이 있어야 한다
        actions = edges[1]["actions"]
        assert len(actions) == 1
        assert actions[0]["actionType"] == "setMotionMode"
        assert actions[0]["actionParameters"] == [{"key": "mode", "value": "forward"}]

    def test_straight_path_has_no_forward_action(self, path_straight):
        """
        직선 경로(회전 없음)에서는 reverse만 삽입되고 forward는 생략된다.
        """
        edges = build_edges(path_straight)

        # 첫 번째 엣지: reverse
        assert edges[0]["actions"][0]["actionParameters"] == [{"key": "mode", "value": "reverse"}]
        # 두 번째 엣지: 액션 없음
        assert edges[1]["actions"] == []

    def test_forward_start_inserts_forward_on_first_edge(self, path_three):
        """start_motion_mode='forward' 일 때 첫 엣지 액션은 forward 가 된다."""
        edges = build_edges(path_three, start_motion_mode="forward")

        assert edges[0]["actions"][0]["actionParameters"] == [{"key": "mode", "value": "forward"}]

    def test_forward_start_has_no_action_after_turn(self, path_three):
        """
        start_motion_mode='forward' + 회전 있는 경로 →
        이미 forward 이므로 회전 직후에도 추가 액션을 삽입하지 않는다 (forward 유지).
        """
        edges = build_edges(path_three, start_motion_mode="forward")

        # 첫 엣지만 forward, 회전 직후 엣지는 액션 없음
        assert edges[0]["actions"][0]["actionParameters"] == [{"key": "mode", "value": "forward"}]
        assert edges[1]["actions"] == []

    def test_forward_start_on_straight_path_has_no_extra_action(self, path_straight):
        """forward 시작 + 직선만 → 첫 엣지 forward, 나머지 액션 없음."""
        edges = build_edges(path_straight, start_motion_mode="forward")

        assert edges[0]["actions"][0]["actionParameters"] == [{"key": "mode", "value": "forward"}]
        assert edges[1]["actions"] == []

    def test_default_start_motion_mode_is_reverse(self, path_three):
        """start_motion_mode 인자를 생략하면 기존 동작(reverse)이 유지된다."""
        edges_default = build_edges(path_three)
        edges_explicit = build_edges(path_three, start_motion_mode="reverse")

        assert (
            edges_default[0]["actions"][0]["actionParameters"]
            == edges_explicit[0]["actions"][0]["actionParameters"]
            == [{"key": "mode", "value": "reverse"}]
        )

    def test_middle_edges_have_no_actions(self, path_three):
        """회전이 있는 경로에서 첫/forward 삽입 엣지를 제외한 나머지는 actions가 비어 있다."""
        # path_three는 엣지가 2개뿐이므로 첫 번째=reverse, 두 번째=forward
        # 엣지가 4개 이상인 경로를 사용해 중간 엣지 검증
        path_long = [
            {"apriltag_id": 1,  "pos_x": 0.0, "pos_y": 0.0},
            {"apriltag_id": 2,  "pos_x": 5.0, "pos_y": 0.0},
            {"apriltag_id": 3,  "pos_x": 5.0, "pos_y": 3.0},  # 회전
            {"apriltag_id": 4,  "pos_x": 5.0, "pos_y": 6.0},
            {"apriltag_id": 5,  "pos_x": 5.0, "pos_y": 9.0},
        ]
        edges = build_edges(path_long)

        assert edges[0]["actions"][0]["actionParameters"] == [{"key": "mode", "value": "reverse"}]
        assert edges[1]["actions"][0]["actionParameters"] == [{"key": "mode", "value": "forward"}]
        # 나머지 엣지는 액션 없음
        assert edges[2]["actions"] == []
        assert edges[3]["actions"] == []


# ── build_nodes_and_edges ─────────────────────────────────────────────────────

class TestBuildNodesAndEdges:
    def test_dag_sequence_interleaved(self, path_three):
        """nodes와 edges의 sequenceId가 1,2,3,4,5 순으로 교대 배치된다."""
        nodes, edges = build_nodes_and_edges(path_three)

        node_seqs = [n["sequenceId"] for n in nodes]
        edge_seqs = [e["sequenceId"] for e in edges]

        # 전체를 합쳐 정렬하면 1~5가 연속으로 나와야 한다
        all_seqs = sorted(node_seqs + edge_seqs)
        assert all_seqs == [1, 2, 3, 4, 5]

    def test_edge_count_equals_node_count_minus_one(self, path_three):
        """엣지 수는 항상 노드 수 - 1이다."""
        nodes, edges = build_nodes_and_edges(path_three)
        assert len(edges) == len(nodes) - 1


# ── new_order_id / next_header_id ────────────────────────────────────────────

class TestIdGeneration:
    UUID_PATTERN = re.compile(
        r"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$"
    )

    def test_new_order_id_is_uuid_v4(self):
        """new_order_id()는 UUID v4 형식의 문자열을 반환한다."""
        oid = new_order_id()
        assert self.UUID_PATTERN.match(oid), f"UUID v4 형식이 아닙니다: {oid}"

    def test_new_order_id_is_unique(self):
        """연속 호출 시 매번 다른 값을 반환한다."""
        ids = {new_order_id() for _ in range(100)}
        assert len(ids) == 100

    def test_next_header_id_increments(self):
        """next_header_id()는 이전 값보다 1 큰 값을 반환한다."""
        assert next_header_id(0) == 1
        assert next_header_id(41) == 42

    def test_next_header_id_resets_at_max(self):
        """2^31 - 1 도달 시 0으로 리셋된다."""
        assert next_header_id(2**31 - 1) == 0


# ── build_order / VDA5050Order ────────────────────────────────────────────────

class TestBuildOrder:
    def _make_order(self, path, **kwargs) -> VDA5050Order:
        defaults = dict(
            serial_number="robot1",
            order_id=new_order_id(),
            header_id=1,
            task_id=3,
            task_type="move",
            seq=1,
            destination="slot",
            serialized_path=path,
        )
        defaults.update(kwargs)
        return build_order(**defaults)

    def test_returns_vda5050_order_instance(self, path_two):
        """build_order()는 VDA5050Order 인스턴스를 반환한다."""
        order = self._make_order(path_two)
        assert isinstance(order, VDA5050Order)

    def test_header_fields_are_correct(self, path_two):
        """VDA5050 공통 헤더 필드가 올바르게 설정된다."""
        order = self._make_order(path_two, serial_number="robot2", header_id=7)

        assert order.version == "2.0.0"
        assert order.manufacturer == "apro"
        assert order.serialNumber == "robot2"
        assert order.headerId == 7

    def test_project_fields_are_correct(self, path_two):
        """프로젝트 확장 필드(taskId, taskType, destination, seq)가 올바르게 설정된다."""
        order = self._make_order(
            path_two, task_id=5, task_type="move", destination="entry", seq=2
        )
        assert order.taskId == 5
        assert order.taskType == "move"
        assert order.destination == "entry"
        assert order.seq == 2

    def test_nodes_and_edges_count(self, path_three):
        """노드 3개 경로 → nodes 3개, edges 2개."""
        order = self._make_order(path_three)
        assert len(order.nodes) == 3
        assert len(order.edges) == 2

    def test_lift_task_has_no_destination(self, path_single):
        """lift/lower 태스크는 destination이 None이어야 한다."""
        order = self._make_order(path_single, task_type="lift", destination=None)
        assert order.destination is None

    def test_order_update_id_default_is_zero(self, path_two):
        """MVP에서 orderUpdateId 기본값은 0이다."""
        order = self._make_order(path_two)
        assert order.orderUpdateId == 0


# ── 유효성 검증 실패 케이스 ───────────────────────────────────────────────────

class TestValidationErrors:
    def test_invalid_serial_number_raises(self, path_two):
        """robot + 숫자 형식이 아닌 serialNumber는 ValidationError를 발생시킨다."""
        with pytest.raises(ValidationError, match="serialNumber"):
            build_order(
                serial_number="AGV-01",
                order_id=new_order_id(),
                header_id=1,
                task_id=1,
                task_type="move",
                seq=1,
                serialized_path=path_two,
            )

    def test_empty_path_raises(self):
        """빈 경로는 nodes가 없으므로 ValidationError를 발생시킨다."""
        with pytest.raises(ValidationError):
            build_order(
                serial_number="robot1",
                order_id=new_order_id(),
                header_id=1,
                task_id=1,
                task_type="move",
                seq=1,
                serialized_path=[],
            )

    def test_invalid_task_type_raises(self, path_two):
        """허용되지 않는 task_type은 ValidationError를 발생시킨다."""
        with pytest.raises(ValidationError):
            build_order(
                serial_number="robot1",
                order_id=new_order_id(),
                header_id=1,
                task_id=1,
                task_type="fly",  # type: ignore[arg-type]
                seq=1,
                serialized_path=path_two,
            )


# ── JSON 출력 확인 ────────────────────────────────────────────────────────────

class TestMqttPayload:
    def test_payload_is_valid_json(self, path_two):
        """to_mqtt_payload()는 파싱 가능한 JSON 문자열을 반환한다."""
        order = build_order(
            serial_number="robot1",
            order_id=new_order_id(),
            header_id=1,
            task_id=3,
            task_type="move",
            seq=1,
            destination="slot",
            serialized_path=path_two,
        )
        payload = order.to_mqtt_payload()
        parsed = json.loads(payload)

        assert parsed["version"] == "2.0.0"
        assert parsed["manufacturer"] == "apro"
        assert parsed["serialNumber"] == "robot1"
        assert parsed["taskType"] == "move"
        assert len(parsed["nodes"]) == 2
        assert len(parsed["edges"]) == 1

    def test_payload_nodes_have_position(self, path_two):
        """직렬화된 JSON의 nodes에 nodePosition이 포함된다."""
        order = build_order(
            serial_number="robot1",
            order_id=new_order_id(),
            header_id=1,
            task_id=3,
            task_type="move",
            seq=1,
            serialized_path=path_two,
        )
        parsed = json.loads(order.to_mqtt_payload())
        node = parsed["nodes"][0]

        assert "nodePosition" in node
        assert node["nodePosition"]["x"] == 0.0
        assert node["nodePosition"]["y"] == 0.0
        assert node["nodePosition"]["mapId"] == "apro_map"

    def test_payload_edge_ids_follow_convention(self, path_two):
        """edgeId는 '{startNodeId}_{endNodeId}' 형식이어야 한다."""
        order = build_order(
            serial_number="robot1",
            order_id=new_order_id(),
            header_id=1,
            task_id=3,
            task_type="move",
            seq=1,
            serialized_path=path_two,
        )
        parsed = json.loads(order.to_mqtt_payload())
        edge = parsed["edges"][0]

        assert edge["edgeId"] == f"{edge['startNodeId']}_{edge['endNodeId']}"

    def test_payload_first_edge_contains_reverse_action(self, path_three):
        """직렬화된 JSON의 첫 번째 엣지에 setMotionMode: reverse 액션이 포함된다."""
        order = build_order(
            serial_number="robot1",
            order_id=new_order_id(),
            header_id=1,
            task_id=3,
            task_type="move",
            seq=1,
            destination="slot",
            serialized_path=path_three,
        )
        parsed = json.loads(order.to_mqtt_payload())
        first_edge_actions = parsed["edges"][0]["actions"]

        assert len(first_edge_actions) == 1
        action = first_edge_actions[0]
        assert action["actionType"] == "setMotionMode"
        assert action["blockingType"] == "HARD"
        assert action["actionParameters"] == [{"key": "mode", "value": "reverse"}]

    def test_payload_forward_action_after_turn(self, path_three):
        """
        path_three는 첫 번째 엣지 이후 회전 — 두 번째 엣지에 forward 액션이 직렬화된다.
        """
        order = build_order(
            serial_number="robot1",
            order_id=new_order_id(),
            header_id=1,
            task_id=3,
            task_type="move",
            seq=1,
            destination="slot",
            serialized_path=path_three,
        )
        parsed = json.loads(order.to_mqtt_payload())
        second_edge_actions = parsed["edges"][1]["actions"]

        assert len(second_edge_actions) == 1
        assert second_edge_actions[0]["actionParameters"] == [{"key": "mode", "value": "forward"}]
