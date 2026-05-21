#!/usr/bin/env python3
"""풀맵(C=7) parking world SDF 생성기 — Task 5.

backend/apro/graph/builder.py 의 좌표 공식을 복제해 28 슬롯 + 51 AprilTag +
standby/entry/exit 영역 마커가 들어간 parking_full.sdf 를 생성한다.

실행:
  python3 simulation/scripts/generate_parking_world.py \
    --cols 7 \
    --output simulation/ws/src/apro_sim/worlds/parking_full.sdf

backend 의 PARKING_COLS 가 바뀌면 이 스크립트를 다시 돌려 재생성.
"""
import argparse
from pathlib import Path

# backend/apro/graph/builder.py 의 상수 복제 (단일 진실의 원천은 builder.py)
SLOT_COL_GAP_M = 0.5
SLOT_CX_GAP_M = 0.7
CX_ZX_GAP_M = 0.875
P_AISLE_GAP_M = 0.875
P2_P3_GAP_M = 0.85

SLOT_SIZE_X = 0.5     # 슬롯 폭 (컬럼 간격과 동일)
SLOT_SIZE_Y = 0.875   # 슬롯 길이 (행 간격과 동일)


def compute_coords(cols: int) -> dict:
    """builder.py:build_node_specs 와 동일한 좌표 매핑 반환."""
    C = cols
    x_cx = -CX_ZX_GAP_M
    x_zx = 0.0
    x_slot = [
        -(C - 1 - i) * SLOT_COL_GAP_M - SLOT_CX_GAP_M - CX_ZX_GAP_M
        for i in range(C)
    ]

    y_p1 = P_AISLE_GAP_M
    y_aisle1 = 0.0
    y_p2 = -P_AISLE_GAP_M
    y_p3 = y_p2 - P2_P3_GAP_M
    y_aisle2 = y_p3 - P_AISLE_GAP_M
    y_p4 = y_aisle2 - P_AISLE_GAP_M

    return {
        "x_slot": x_slot,
        "x_cx": x_cx,
        "x_zx": x_zx,
        "y_p1": y_p1, "y_aisle1": y_aisle1, "y_p2": y_p2,
        "y_p3": y_p3, "y_aisle2": y_aisle2, "y_p4": y_p4,
    }


def slot_line_visuals(name_prefix: str, x: float, y: float, color: str = "1 1 1 1") -> str:
    """슬롯 4변 경계선 visual (line thickness 0.02m)."""
    hx = SLOT_SIZE_X / 2
    hy = SLOT_SIZE_Y / 2
    return f"""
        <visual name="{name_prefix}_top">
          <pose>{x} {y + hy} 0.001 0 0 0</pose>
          <geometry><box><size>{SLOT_SIZE_X} 0.02 0.002</size></box></geometry>
          <material><ambient>{color}</ambient><diffuse>{color}</diffuse></material>
        </visual>
        <visual name="{name_prefix}_bottom">
          <pose>{x} {y - hy} 0.001 0 0 0</pose>
          <geometry><box><size>{SLOT_SIZE_X} 0.02 0.002</size></box></geometry>
          <material><ambient>{color}</ambient><diffuse>{color}</diffuse></material>
        </visual>
        <visual name="{name_prefix}_left">
          <pose>{x - hx} {y} 0.001 0 0 0</pose>
          <geometry><box><size>0.02 {SLOT_SIZE_Y} 0.002</size></box></geometry>
          <material><ambient>{color}</ambient><diffuse>{color}</diffuse></material>
        </visual>
        <visual name="{name_prefix}_right">
          <pose>{x + hx} {y} 0.001 0 0 0</pose>
          <geometry><box><size>0.02 {SLOT_SIZE_Y} 0.002</size></box></geometry>
          <material><ambient>{color}</ambient><diffuse>{color}</diffuse></material>
        </visual>"""


def apriltag_visual(name_prefix: str, x: float, y: float) -> str:
    """AprilTag 시각 마커 (8cm 흰 박스 + 4cm 검정 박스)."""
    return f"""
        <visual name="{name_prefix}_outer">
          <pose>{x} {y} 0.005 0 0 0</pose>
          <geometry><box><size>0.08 0.08 0.005</size></box></geometry>
          <material><ambient>1 1 1 1</ambient><diffuse>1 1 1 1</diffuse></material>
        </visual>
        <visual name="{name_prefix}_inner">
          <pose>{x} {y} 0.006 0 0 0</pose>
          <geometry><box><size>0.04 0.04 0.005</size></box></geometry>
          <material><ambient>0 0 0 1</ambient><diffuse>0 0 0 1</diffuse></material>
        </visual>"""


def zone_marker(name_prefix: str, x: float, y: float, color: str, size: float = 0.3) -> str:
    """zone 영역 표시 (standby/entry/exit 구역 색 박스)."""
    return f"""
        <visual name="{name_prefix}_zone">
          <pose>{x} {y} 0.002 0 0 0</pose>
          <geometry><box><size>{size} {size} 0.003</size></box></geometry>
          <material><ambient>{color}</ambient><diffuse>{color}</diffuse></material>
        </visual>"""


def generate_sdf(cols: int) -> str:
    coords = compute_coords(cols)
    C = cols

    # 격자 폭/높이 계산 (월드 크기 자동 조정)
    map_x_min = coords["x_slot"][0] - SLOT_SIZE_X
    map_x_max = coords["x_zx"] + 1.0
    map_y_max = coords["y_p1"] + SLOT_SIZE_Y
    map_y_min = coords["y_p4"] - SLOT_SIZE_Y
    ground_size_x = max(10.0, (map_x_max - map_x_min) * 1.5)
    ground_size_y = max(10.0, (map_y_max - map_y_min) * 1.5)

    # 슬롯 라인 생성 (P1, P2, P3, P4)
    slot_lines = ""
    for i in range(C):
        x = coords["x_slot"][i]
        slot_lines += slot_line_visuals(f"p1_{i}", x, coords["y_p1"])
        slot_lines += slot_line_visuals(f"p2_{i}", x, coords["y_p2"])
        slot_lines += slot_line_visuals(f"p3_{i}", x, coords["y_p3"])
        slot_lines += slot_line_visuals(f"p4_{i}", x, coords["y_p4"])

    # AprilTag 마커 — 모든 슬롯 + cx + zx 노드
    apriltags = ""
    for i in range(C):
        x = coords["x_slot"][i]
        for y_label, y in [("p1", coords["y_p1"]), ("p2", coords["y_p2"]),
                            ("p3", coords["y_p3"]), ("p4", coords["y_p4"]),
                            ("a1", coords["y_aisle1"]), ("a2", coords["y_aisle2"])]:
            apriltags += apriltag_visual(f"tag_{y_label}_{i}", x, y)

    # cx 컬럼 AprilTag
    for y_label, y in [("p1", coords["y_p1"]), ("a1", coords["y_aisle1"]),
                        ("p2", coords["y_p2"]), ("p3", coords["y_p3"]),
                        ("a2", coords["y_aisle2"]), ("p4", coords["y_p4"])]:
        apriltags += apriltag_visual(f"tag_cx_{y_label}", coords["x_cx"], y)

    # zx 컬럼 (entry/standby/exit) AprilTag
    apriltags += apriltag_visual("tag_entry", coords["x_zx"], coords["y_p1"])
    apriltags += apriltag_visual("tag_standby", coords["x_zx"], coords["y_aisle1"])
    apriltags += apriltag_visual("tag_exit", coords["x_zx"], coords["y_p2"])

    # 영역 마커 — standby (파랑), entry (초록), exit (주황)
    zones = ""
    zones += zone_marker("standby", coords["x_zx"], coords["y_aisle1"], "0.1 0.3 0.8 0.5")
    zones += zone_marker("entry",   coords["x_zx"], coords["y_p1"],     "0.1 0.7 0.2 0.5")
    zones += zone_marker("exit",    coords["x_zx"], coords["y_p2"],     "0.9 0.5 0.1 0.5")

    sdf = f"""<?xml version="1.0" ?>
<!--
  자동 생성: simulation/scripts/generate_parking_world.py (cols={cols})
  backend/apro/graph/builder.py 의 좌표 공식 기반 풀맵 (C={cols}).
  수동 수정 금지 — 변경 시 generator 다시 실행.
-->
<sdf version="1.10">
  <world name="parking">

    <physics name="2x" type="ignored">
      <max_step_size>0.002</max_step_size>
      <real_time_factor>2.0</real_time_factor>
      <real_time_update_rate>1000</real_time_update_rate>
    </physics>

    <plugin filename="gz-sim-physics-system"
            name="gz::sim::systems::Physics"/>
    <plugin filename="gz-sim-user-commands-system"
            name="gz::sim::systems::UserCommands"/>
    <plugin filename="gz-sim-scene-broadcaster-system"
            name="gz::sim::systems::SceneBroadcaster"/>
    <plugin filename="gz-sim-sensors-system"
            name="gz::sim::systems::Sensors">
      <render_engine>ogre2</render_engine>
    </plugin>

    <light type="directional" name="sun">
      <cast_shadows>true</cast_shadows>
      <pose>0 0 10 0 0 0</pose>
      <diffuse>1 1 1 1</diffuse>
      <specular>0.2 0.2 0.2 1</specular>
      <direction>-0.5 0.3 -1</direction>
    </light>

    <!-- 주차장 바닥 -->
    <model name="ground">
      <static>true</static>
      <link name="ground_link">
        <visual name="ground_visual">
          <geometry>
            <plane>
              <normal>0 0 1</normal>
              <size>{ground_size_x} {ground_size_y}</size>
            </plane>
          </geometry>
          <material>
            <ambient>0.25 0.25 0.28 1</ambient>
            <diffuse>0.30 0.30 0.33 1</diffuse>
          </material>
        </visual>
        <collision name="ground_collision">
          <geometry>
            <plane>
              <normal>0 0 1</normal>
              <size>{ground_size_x} {ground_size_y}</size>
            </plane>
          </geometry>
          <surface>
            <friction>
              <ode><mu>1.0</mu><mu2>1.0</mu2></ode>
            </friction>
          </surface>
        </collision>
      </link>
    </model>

    <!-- 슬롯 경계선 ({C * 4} 슬롯) -->
    <model name="slot_lines">
      <static>true</static>
      <link name="lines_link">{slot_lines}
      </link>
    </model>

    <!-- AprilTag 시각 마커 (실제 측위는 Gazebo ground truth) -->
    <model name="apriltags">
      <static>true</static>
      <link name="tags_link">{apriltags}
      </link>
    </model>

    <!-- 영역 마커 (standby 파랑, entry 초록, exit 주황) -->
    <model name="zones">
      <static>true</static>
      <link name="zones_link">{zones}
      </link>
    </model>

  </world>
</sdf>
"""
    return sdf


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--cols', type=int, default=7,
                        help='PARKING_COLS 값 (1=시연맵, 7=풀맵)')
    parser.add_argument('--output', type=str,
                        default='simulation/ws/src/apro_sim/worlds/parking_full.sdf',
                        help='출력 SDF 파일 경로')
    args = parser.parse_args()

    sdf = generate_sdf(args.cols)
    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(sdf, encoding='utf-8')
    print(f'Generated: {out_path} (cols={args.cols})')

    coords = compute_coords(args.cols)
    print(f'  Map x range: [{coords["x_slot"][0] - SLOT_SIZE_X/2:.2f}, '
          f'{coords["x_zx"] + 0.5:.2f}] m')
    print(f'  Map y range: [{coords["y_p4"] - SLOT_SIZE_Y/2:.2f}, '
          f'{coords["y_p1"] + SLOT_SIZE_Y/2:.2f}] m')
    print(f'  Standby: ({coords["x_zx"]}, {coords["y_aisle1"]})')
    print(f'  Entry:   ({coords["x_zx"]}, {coords["y_p1"]})')
    print(f'  Exit:    ({coords["x_zx"]}, {coords["y_p2"]})')


if __name__ == '__main__':
    main()
