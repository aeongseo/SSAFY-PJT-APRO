# Gazebo 시뮬레이션 환경 세팅 가이드

> **목적**: 시연 PC(또는 새 PC)에서 Gazebo Harmonic 기반 시뮬레이션 환경을 1회차에 통과시키기 위한 검증된 가이드.
>
> **검증 환경**: Windows 11 + WSL2 (Ubuntu 24.04.4 LTS) + NVIDIA driver 591.74 + RTX 4050
>
> **시연 PC 목표 환경**: Windows 11 + WSL2 (Ubuntu 24.04) + RTX 4070/Ti, RAM 32GB
>
> **예상 소요**: 가이드 따라하면 2~4h

---

## Step 0. 사전 환경 확인

### Windows 측 (관리자 PowerShell)

```powershell
wsl -l -v
nvidia-smi
```

`Ubuntu-24.04` 없으면 설치:
```powershell
wsl --install -d Ubuntu-24.04
wsl --set-default Ubuntu-24.04
```

### Ubuntu-24.04 안에서

```bash
df -h /         # 최소 30GB 여유
lsb_release -a  # Ubuntu 24.04 (noble) 필수
free -h         # 최소 8GB
nproc           # 최소 4
```

### 최소 요구

- Ubuntu 24.04 (ROS2 Jazzy 전용)
- NVIDIA driver 535+ (WSLg GPU 가속용)
- 디스크 30GB+, RAM 8GB+

---

## Step 1. WSL Ubuntu-24.04 진입

git bash 또는 PowerShell:
```bash
wsl --set-default Ubuntu-24.04
wsl -d Ubuntu-24.04
```

Docker Desktop 팝업 뜨면 **"Skip WSL distro integration"** 선택 (시뮬엔 영향 없음).

---

## Step 2. locale UTF-8 보장

```bash
locale
```

`UTF-8` 안 보이면:
```bash
sudo apt update
sudo apt install -y locales
sudo locale-gen en_US en_US.UTF-8
sudo update-locale LC_ALL=en_US.UTF-8 LANG=en_US.UTF-8
export LANG=en_US.UTF-8
```

---

## Step 3. ROS2 apt 저장소 등록

```bash
sudo apt install -y software-properties-common curl
sudo add-apt-repository universe -y

export ROS_APT_SOURCE_VERSION=$(curl -s https://api.github.com/repos/ros-infrastructure/ros-apt-source/releases/latest | grep -F "tag_name" | awk -F\" '{print $4}')
echo "ROS apt source version: $ROS_APT_SOURCE_VERSION"

curl -L -o /tmp/ros2-apt-source.deb \
  "https://github.com/ros-infrastructure/ros-apt-source/releases/download/${ROS_APT_SOURCE_VERSION}/ros2-apt-source_${ROS_APT_SOURCE_VERSION}.$(. /etc/os-release && echo $VERSION_CODENAME)_all.deb"

sudo apt install -y /tmp/ros2-apt-source.deb
```

---

## Step 4. ROS2 Jazzy Desktop 설치 (10~20분)

```bash
sudo apt update
sudo apt upgrade -y
sudo apt install -y ros-jazzy-desktop ros-dev-tools
```

---

## Step 5. ROS2 환경 활성화 + 검증

```bash
echo "source /opt/ros/jazzy/setup.bash" >> ~/.bashrc
source /opt/ros/jazzy/setup.bash
ros2 --help | head -5
```

검증 (선택, talker/listener):

터미널 A:
```bash
ros2 run demo_nodes_cpp talker
```

터미널 B (`wsl -d Ubuntu-24.04` 새로 열기):
```bash
source /opt/ros/jazzy/setup.bash
ros2 run demo_nodes_cpp listener
```

A의 메시지를 B가 받으면 통과. Ctrl+C로 둘 다 종료.

---

## Step 6. Gazebo Harmonic + ros_gz 설치

ROS2 Jazzy의 공식 짝꿍 = Gazebo Harmonic.

```bash
sudo apt update
sudo apt install -y curl lsb-release gnupg

sudo curl https://packages.osrfoundation.org/gazebo.gpg --output /usr/share/keyrings/pkgs-osrf-archive-keyring.gpg
echo "deb [arch=$(dpkg --print-architecture) signed-by=/usr/share/keyrings/pkgs-osrf-archive-keyring.gpg] http://packages.osrfoundation.org/gazebo/ubuntu-stable $(lsb_release -cs) main" | sudo tee /etc/apt/sources.list.d/gazebo-stable.list > /dev/null

sudo apt update
sudo apt install -y gz-harmonic

sudo apt install -y \
  ros-jazzy-ros-gz \
  ros-jazzy-ros-gz-bridge \
  ros-jazzy-ros-gz-sim \
  ros-jazzy-ros-gz-interfaces
```

검증:
```bash
gz sim --version            # Gazebo Sim, version 8.x.x
ros2 pkg list | grep ros_gz # ros_gz, ros_gz_bridge, ... 6개
```

---

## Step 7. Gazebo Hello World

```bash
gz sim empty.sdf
```

WSLg를 통해 Gazebo GUI 창이 Windows 데스크탑에 떠야 한다.
- 검정 바닥 + 격자 + 빈 하늘 보임
- 좌상단 ▶ play 버튼 → 시뮬레이션 시간 증가 확인
- Ctrl+C로 종료

---

## Step 8. ros_gz_bridge 검증 (cmd_vel → 박스 움직이기)

ros_gz 데모로 통합 검증.

**터미널 A**:
```bash
ros2 launch ros_gz_sim_demos diff_drive.launch.py
```

Gazebo 창 + 작은 차량 모델. ▶ 플레이.

**터미널 B**:
```bash
source /opt/ros/jazzy/setup.bash
ros2 topic list | grep cmd_vel
ros2 topic pub --rate 10 /model/vehicle_blue/cmd_vel geometry_msgs/msg/Twist "{linear: {x: 0.5}, angular: {z: 0.0}}"
```

파란 차량이 전진하면 통합 통과.

---

## Step 9. 프로젝트 빌드 (Task 2 이후 채워짐)

```bash
cd /mnt/c/Users/SSAFY/Desktop/S14P31A109/simulation/ws
colcon build --symlink-install
source install/setup.bash
```

---

## Step 10. 시뮬레이션 실행 (Task 6 이후 채워짐)

```bash
# bash ../scripts/start_demo.sh
```

---

## 트러블슈팅

### sudo 비밀번호 모를 때
git bash 또는 PowerShell에서:
```bash
wsl -d Ubuntu-24.04 -u root
passwd ssafy
exit
```

### Docker Desktop이 자꾸 Ubuntu-24.04 통합 시도할 때
Docker Desktop > Settings > Resources > WSL Integration > Ubuntu-24.04 토글 OFF

### WSL2 안에서 인터넷 안 됨 (apt update 실패, ping 8.8.8.8 실패)

**원인 빈도순:**
1. 모바일 핫스팟 사용 중 — WSL2 기본 NAT가 핫스팟과 충돌
2. VPN/회사 프록시
3. WSL2 가상 네트워크 어댑터 stale 상태

**1차 시도 — WSL 재시작:**
```bash
wsl --shutdown
wsl -d Ubuntu-24.04
ping -c 2 8.8.8.8
```

**2차 시도 — mirrored networking 모드 (핫스팟 환경에 권장):**

git bash 또는 PowerShell:
```bash
cat > /c/Users/SSAFY/.wslconfig <<EOF
[wsl2]
networkingMode=mirrored
dnsTunneling=true
firewall=true
autoProxy=true
EOF

wsl --shutdown
wsl -d Ubuntu-24.04
ping -c 2 8.8.8.8
curl -I https://github.com
```

mirrored 모드는 호스트 네트워크 인터페이스를 그대로 공유. WSL 2.0+ 필요.

**3차 시도 — DNS만 문제인 경우:**
```bash
sudo bash -c 'cat > /etc/resolv.conf <<EOF
nameserver 8.8.8.8
nameserver 1.1.1.1
EOF'

sudo bash -c 'cat > /etc/wsl.conf <<EOF
[network]
generateResolvConf = false
EOF'
```

**되돌리기 (mirrored가 다른 부작용 일으킬 때):**
`.wslconfig` 에서 `networkingMode=mirrored` 줄 삭제 또는 `NAT` 로 변경 → `wsl --shutdown`

### Gazebo 창이 안 뜨거나 검정 화면

- WSLg 자체 문제: Windows 측에서 `wsl --update`
- GPU 패스스루: `nvidia-smi` 가 WSL 안에서 작동하는지 확인 (`ls /usr/lib/wsl/lib/` 에 nvidia 라이브러리 보여야 함)
- 환경변수: `echo $DISPLAY` 가 `:0` 같은 값으로 설정돼 있는지

---

## 검증된 버전 (작성 시점)

| 항목 | 버전 |
|---|---|
| Windows | 11 |
| Ubuntu | 24.04.4 LTS (noble) |
| ROS2 | Jazzy (ros-jazzy-desktop) |
| Gazebo | Harmonic (gz sim 8.x) |
| NVIDIA driver | 591.74 |
| CUDA | 13.1 |

---

## 진행 로그 (Task 단위)

작업 중 발견한 막힘 / 결정사항을 시간 순으로 기록.
시연 PC 셋업할 때 같은 함정에 빠지지 않게.

### 2026-05-17 — Task 1: 워크스페이스 초기 구조

- **환경 검증 결과 (작업 PC)**
  - 디스크 955GB 여유 / 1TB
  - RAM 15GB, CPU 20코어
  - GPU RTX 4050 6GB, driver 591.74

- **막힘 1: WSL2 인터넷 안 됨 (모바일 핫스팟 사용 중)**
  - 증상: `ping 8.8.8.8` → "Destination Host Unreachable", `apt update` → "Network is unreachable"
  - 원인: 핫스팟 환경에서 WSL2 기본 NAT가 호스트 라우팅과 충돌
  - 해결: 트러블슈팅 섹션의 mirrored networking 모드 또는 일반 와이파이 전환
  - 교훈: 시연 장소 와이파이를 미리 점검할 것. 핫스팟 시연은 위험

- **막힘 2: sudo 비밀번호**
  - WSL2 Ubuntu-24.04 사용자(`ssafy`) 비밀번호를 모르면 트러블슈팅 섹션 참조

- **결정: 작업 위치**
  - 레포 루트의 `/simulation/` top-level 디렉토리
  - 실로봇 코드(`/robot/`)와 분리 → RPi5 배포에 시뮬 패키지 안 섞임
  - 시뮬 ROS2 워크스페이스는 `simulation/ws/` (별도 colcon 빌드)

- **결정: 시뮬에서 비활성화하는 실로봇 패키지**
  - `apro_localization` (AprilTag 측위) → Gazebo ground-truth로 대체
  - `apro_can_bridge` (CAN) → Gazebo plugin이 `/cmd_vel` 직접 발행

- **빌드 검증**
  - `cd simulation/ws && colcon build --symlink-install`
  - `Summary: 1 package finished [15.1s]` 통과

### 2026-05-17 — Task 2: 로봇 URDF + Gazebo spawn

- **결정: 그리퍼 방식**
  - 현대위아 실물 방식 (롤러 회전식) 채택
  - 한 로봇당 4개 롤러 (좌앞/좌뒤/우앞/우뒤), continuous 조인트
  - 실제 attach는 Task 3의 DetachableJoint로

- **막힘 1: `robot_description` YAML 파싱 에러**
  - 증상: `Unable to parse the value of parameter robot_description as yaml`
  - 원인: `Command(['xacro', path])` 결과가 그대로 robot_state_publisher에 넘어가면 YAML로 파싱 시도
  - 해결: `ParameterValue(Command(...), value_type=str)` 로 명시적 string 타입 지정
  - 위치: `launch/spawn_robot.launch.py`

- **막힘 2: cmd_vel 정지가 안 됨 (Ctrl+C로 안 멈춤)**
  - 증상: `ros2 topic pub --rate 10 /cmd_vel ...` 종료 후에도 로봇 계속 움직임
  - 원인: MecanumDrive plugin은 last-value-wins. publisher 종료해도 마지막 cmd_vel 유지
  - 해결: 정지 시 `ros2 topic pub --once /cmd_vel ... "{linear: {x: 0.0}}"` 한 번 발행
  - 비고: 실로봇에서도 동일. Task 4 이후 follower가 도착 시 0속도 자동 발행

- **막힘 3 (미해결, Task 4로 이월): 메카넘 사선 물리 동작**
  - 증상: `cmd_vel` 에 `linear.y` 보내면 odom은 변화 보고하지만 Gazebo 안에서 시각적으로 옆으로 안 움직임
  - 원인: Gazebo MecanumDrive plugin은 운동학을 *계산*만 함. cylinder 휠은 45° 롤러가 없어 측방 추진력 없음
  - 진단: `ros2 topic echo /odom --field twist.twist` → `linear.y: 0.199...` 정확히 출력됨
  - 해결 계획: Task 4에서 `gz::sim::systems::VelocityControl` plugin으로 교체 또는
              `/cmd_vel` 받아 모델 pose 직접 텔레포트하는 노드 추가
  - 전진/회전은 정상 작동, 페어 follower의 회전 모드 시 사선 필요하므로 Task 4에 필수 해결

- **빌드/실행 검증**
  - `ros2 launch apro_sim spawn_robot.launch.py` 성공
  - Gazebo 창에 검은 차체 + 흰 마커 + 노란 롤러 4개 + 검은 휠 4개 보임
  - 전진 (`linear.x=0.2`) ✓, 회전 (`angular.z=0.5`) ✓, 사선 (`linear.y`) ✗ (위 막힘 3)

### 2026-05-17 — Task 3: 주차장 world + 차량 + 그리퍼 attach

- **결정: 시연 시나리오 단순화**
  - 차량은 시작 시 로봇 위에 결합된 상태로 spawn
  - 시연 동선: "들고 출발 → 슬롯 도착 → detach → 빠져나옴"
  - "잡으러 진입 → 결합" 단계는 시각화 생략 (시연 임팩트는 운반/하차)
  - Gazebo DetachableJoint plugin이 1회성이라 attach 재시도 불가

- **결정: Task 3은 단일 로봇 PoC, 페어 운반은 Task 5에서 namespace와 함께**
  - 현대위아 실제 방식 = 페어 2대가 차량 앞바퀴/뒷바퀴 양쪽에서 운반
  - Task 3은 DetachableJoint 메커니즘 검증용 단일 로봇 attach
  - Task 5에서 2대 spawn + 각자 DetachableJoint로 동시 attach

- **막힘 1: car.sdf 의 SDF 파싱 에러**
  - 증상: `Error reading element <pose>`, `Unable to read file`
  - 원인: SDF는 xacro가 아닌데 `${1.5707963}` 같은 xacro 표현식이 들어감
  - 해결: SDF에선 모든 값을 plain 숫자로 (`1.5707963`)
  - 교훈: SDF와 xacro는 별개 파서. .sdf 파일에 `${...}` 절대 금지

- **막힘 2: DetachableJoint 가 `base_link` 못 찾음**
  - 증상: `[Err] Link with name base_link not found in model robot1`
  - 진단: `gz model -m robot1` 으로 link 목록 확인 → base_link 없고 base_footprint 만 있음
  - 원인: URDF→SDF 변환 시 fixed joint (base_footprint_joint) 가 collapse 되어
          base_link 가 base_footprint 에 흡수됨 (Gazebo 표준 동작)
  - 해결: DetachableJoint `<parent_link>base_footprint</parent_link>` 로 변경
  - 교훈: URDF 의 fixed joint 는 Gazebo 에서 자동 흡수. plugin parameter 에 link 이름 쓸 때
          base_footprint 같은 root link 를 우선 시도. `gz model -m <name>` 으로 확인 가능

- **시각 함정: 차량이 로봇을 가림**
  - 차량(높이 0.12m)이 로봇(높이 0.10m) 위에 spawn 돼서 위에서 보면 차량만 보임
  - Gazebo Entity Tree 에서 car 우클릭 → Hide 로 로봇 확인 가능
  - 또는 카메라 시점 회전 (마우스 드래그)

- **빌드/실행 검증**
  - `ros2 launch apro_sim spawn_world.launch.py` 성공
  - `gz model --list` → 5개 모델 (ground, slot_lines, apriltags, car, robot1) 확인
  - 전진 시 차량 + 로봇 같이 이동 ✓
  - `/lift_cmd "detach"` 발행 시 차량이 그 자리에 남고 로봇만 자유 이동 ✓

### 2026-05-17 — Task 4: amcl_pose 브릿지 + VelocityControl + waypoint follower 연결

- **결정: 메카넘 사선 우회 방식**
  - Gazebo MecanumDrive plugin 은 cylinder 휠로는 사선 추진 불가 (45° 롤러 필요)
  - VelocityControl plugin 으로 교체 — body link 에 cmd_vel 직접 적용
  - 단점: 휠은 visual 회전 안 함, 충돌 시 미끄러짐 없음
  - 장점: 사선 정상, follower pure pursuit + 회전 모드 모두 작동
  - xacro arg `drive_mode=mecanum|velocity` 로 토글 (Task 2/3 spawn_robot.launch.py 회귀 보호)

- **결정: 시뮬 코드 분리**
  - `robot/src/` 의 apro_waypoint_follower, apro_interfaces 를 그대로 사용
  - `simulation/ws/src/` 에 심볼릭 링크 (`ln -s ../../../robot/src/<pkg>`)
  - `.gitignore` 로 링크 자체는 commit 제외 → 실로봇 코드는 단일 SoT
  - 시연 PC 셋업 시 매번 ln -s 재실행 필요 (가이드 추가)

- **막힘 1: URDF base_link 가 SDF 변환 시 base_footprint 로 흡수됨**
  - 증상: DetachableJoint 와 마찬가지로 follower 의 base_frame='base_link' 도 못 찾음
  - 해결: launch 에서 follower 파라미터 override — `base_frame: 'base_footprint'`
  - 교훈: URDF fixed joint child link 는 SDF 변환 시 부모에 흡수, ROS 노드 frame 설정도 같이 바꿔야

- **막힘 2 (핵심): Gazebo Harmonic 의 /clock 이 ROS 측에 안 흐름**
  - 증상: ros2 topic hz /clock → 0Hz, follower control_loop timer 안 돔, 모든 use_sim_time 노드 멈춤
  - 진단: `gz topic -e -t /clock` → 데이터 없음.
          `gz topic -e -t /world/parking/clock` → 데이터 있음.
  - 원인: Gazebo Harmonic 의 Physics plugin 은 /world/<name>/clock 으로만 발행, /clock 안 함
  - 해결: ros_gz_bridge 의 CLI 인자 형식(`topic@ros_type@gz_type`) 은 양쪽 topic 명이 같아야 해서
          /world/parking/clock → /clock 매핑 불가 → **YAML config 사용** (`config/bridge.yaml`)
          `ros_topic_name`, `gz_topic_name`, `direction` 별도 지정
  - 교훈: ros_gz_bridge YAML config 가 CLI 보다 유연하고 가독성 좋음.
          앞으로 모든 launch 에서 YAML 우선

- **막힘 3: ros2 daemon "context is invalid" 에러**
  - 증상: 명령마다 `failed to create timer/publisher, context is not valid`
  - 원인: /clock 안 흐를 때 use_sim_time daemon 에 영향, 또는 단순 stale 캐시
  - 해결: `ros2 daemon stop && ros2 daemon start`
  - 또는: `wsl.exe --shutdown` (WSL 안에선 `wsl` 명령 다른 거라 `.exe` 필수)

- **막힘 4: 로봇 위치 reset 안 됨**
  - 증상: 첫 cmd_vel 테스트로 로봇이 (-1.5, 1.0) → (0.17, 2.51) 이동.
          그 후 test_path_publisher 가 (-1.5, 1.0) 기준 path 발행 →
          cross_track_error 초과 → 즉시 STOPPED_DEVIATION
  - 해결: launch 재시작 또는 `test_path_publisher --ros-args -p start_x:=... -p start_y:=...`
  - 또는: Gazebo 안에서 Edit → Reset world (Ctrl+R)

- **빌드/실행 검증**
  - `ros2 launch apro_sim spawn_world_with_follower.launch.py enable_car:=false` 성공
  - 4개 노드 (bridge, detach_node, gz_pose_to_amcl, apro_waypoint_follower) 정상 기동
  - /clock 992Hz, /amcl_pose 정상, /follower/status 정상
  - `test_path_publisher shape:=forward` → 로봇이 자동으로 ~1m 전진 ✓
  - 직접 cmd_vel `linear.x=0.2 linear.y=0.2` → 대각선 이동 ✓ (VelocityControl 효과)
  - 거리가 약간 짧은 건 pair_axis_distance=0.225 오프셋 + goal_tolerance=0.05 때문 (정상)

### (다음 Task에서 채워짐)
