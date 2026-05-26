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

## Step 8.5. MQTT Python 의존 (paho-mqtt)

apro_mqtt_bridge 는 paho-mqtt 사용:
```bash
sudo apt install -y python3-paho-mqtt
python3 -c "import paho.mqtt.client; print('OK')"
```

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

### EC2 (Lightsail) MQTT broker 1883 외부 접근 불가

**증상:**
PowerShell 또는 시뮬 측에서 `Test-NetConnection k14a109.p.ssafy.io -Port 1883` 가 `TcpTestSucceeded: False` 로 timeout. EC2 안에서는 `nc -zv localhost 1883` 정상.

**원인:** AWS Lightsail firewall 의 inbound rule 에 1883 미허용 (기본 SSH/HTTP/HTTPS 만 열림).

**해결 (콘솔 접근 없는 경우):** EC2 의 docker-compose.override.yml 에 mosquitto 추가 포트 매핑 (이미 SG 열린 8000~8999 대역).
```bash
cd /var/lib/jenkins/workspace/apro-deploy
sudo tee docker-compose.override.yml >/dev/null <<'EOF'
services:
  mosquitto:
    ports:
      - "1883:1883"
      - "8883:8883"
      - "8083:1883"
EOF
sudo docker compose up -d mosquitto
```

시뮬 launch:
```bash
ros2 launch apro_sim spawn_pair.launch.py mqtt_port:=8083
```

**해결 (콘솔 접근 가능):** Lightsail 콘솔 → instance → Networking → IPv4 Firewall → Add rule (Custom TCP / 1883). 영구.

**대안 (임시):** SSH tunnel
```bash
ssh -i <pem> -L 1883:localhost:1883 ubuntu@k14a109.p.ssafy.io
# 시뮬: mqtt_broker:=localhost (기본 port 1883)
```

### `/follower/path` QoS incompatible DURABILITY

**증상:**
```
[follower_node] New publisher discovered on topic '/follower/path', offering incompatible QoS.
No messages will be received from it. Last incompatible policy: DURABILITY
```

**원인:** follower_node 가 TRANSIENT_LOCAL 로 구독, publisher (mqtt_client_node) 가 default(VOLATILE) 로 발행. ROS QoS 호환표상 TL sub + VOLATILE pub = 매칭 X.

**해결:** mqtt_client_node 의 pub_path 를 TL 로 변경 (이미 MR #77 머지). 시뮬 측에선 `git pull` 후 `colcon build --packages-select apro_mqtt_bridge` 로 반영.

### BE dispatcher 가 robot2 한테 task 보냄 (robot1=offline 상태)

**증상:** entry 호출 후 BE 로그 `[dispatcher→mqtt] 발행 | robot=robot2`. 시뮬은 robot1 mqtt_client 만 받는데 dispatch 가 robot2 토픽 → 시뮬 아무 반응 없음.

**원인:** 시뮬 이전 종료 시 mqtt_client_node 가 OFFLINE/CONNECTIONBROKEN 메시지 retain 발행. BE 가 그걸 받아 robot1.status='offline' 으로 기록. BE restart 후 connection topic retain 메시지 처리 전에 entry 호출하면 옛 상태 그대로.

**해결:** 시뮬 켜져있는 상태에서 BE restart 후 **30초 이상 대기**. mqtt_client_node 가 connect → ONLINE retain 발행 → BE 가 robot1=idle 갱신. 그 후 entry 호출.

**검증:**
```bash
sudo docker exec apro-postgres psql -U apro -d apro -c "SELECT robot_code, status FROM robot;"
```
robot1=idle 확인 후 entry 호출. `get_idle_robots` 가 `robot_role='leader'` 필터라 robot1 만 후보 → 자동 선택.

### state.agvPosition 이 0,0 으로 고정 (positionInitialized=false)

**증상:** mosquitto_sub 로 sim state 받으면 `agvPosition: {x:0, y:0, positionInitialized: false}` 고정.

**원인:** state_aggregator 가 **절대 토픽 `/odom`** 구독. 실로봇은 머신마다 1 로봇이라 namespace 없어 매칭 OK. 시뮬은 한 PC 에 2 로봇 → `/robot1/odom`, `/robot2/odom` 으로 분리 → `/odom` 토픽 자체 없음.

**해결:** spawn_pair.launch 에서 mqtt_client_node 를 robot 별 2 인스턴스로 띄우고 namespace + remap. 실로봇 architecture (머신당 1 mqtt_client) 와 일치.
```python
def _mqtt_bridge(robot_id):
    return Node(
        package='apro_mqtt_bridge', executable='mqtt_client_node',
        name='mqtt_client_node', namespace=robot_id,
        parameters=[{'robot_code': robot_id, ...}],
        remappings=[
            ('/odom',            f'/{robot_id}/odom'),
            ('/follower/status', f'/{robot_id}/follower/status'),
            ('/wheel_omega',     f'/{robot_id}/wheel_omega'),
            ('/robot_status',    f'/{robot_id}/robot_status'),
        ],
    )
mqtt_bridge_1 = _mqtt_bridge('robot1')
mqtt_bridge_2 = _mqtt_bridge('robot2')
```

### 시뮬 켜자마자 페어가 즉시 움직임 (entry 안 호출했는데)

**증상:** spawn_pair.launch 기동만 했는데 페어가 출발. 이전 test 잔재.

**원인:** BE 에 이전 사이클의 pending task 가 남아있어 dispatcher 가 자동 재dispatch. 시뮬 connect 하자마자 옛 order 받음.

**해결:** EC2 에서 DB truncate + BE restart.
```bash
sudo docker exec apro-postgres psql -U apro -d apro -c "
DELETE FROM robot_task WHERE status IN ('pending', 'in_progress');
"
sudo docker compose restart backend
```

또는 완전 reset (28 슬롯 재seed 포함):
```bash
sudo docker exec apro-postgres psql -U apro -d apro -c "
TRUNCATE robot_location_log, emergency_log, robot_task, parking_record, parking_slot, robot, apriltag RESTART IDENTITY CASCADE;
"
sudo docker compose restart backend
```

### MQTT broker retain 메시지 잔재 (옛 connection/state 보임)

**증상:** mosquitto_sub 로 connection 또는 state 받으면 옛 시뮬 종료 시점 메시지 (OFFLINE 등) 그대로.

**원인:** mqtt_client_node 가 retain=True 로 발행. 새 메시지 안 오면 broker 가 retain 된 옛 거 계속 전달.

**해결 (특정 토픽 retain 제거):**
```bash
mosquitto_pub -h localhost -p 1883 -t 'uagv/v2/apro/robot1/connection' -r -n
mosquitto_pub -h localhost -p 1883 -t 'uagv/v2/apro/robot1/state' -r -n
# robot2 도 동일
```
(`-r -n` = empty retain payload = retain 제거)

### 페어가 무한 후진/곡선 — pure_pursuit + reverse 결함 (보류)

**증상:** BE 가 첫 move task 를 `reverse=True` 로 발행하면 페어가 path 추종 못 하고 무한 후진 또는 곡선 주행.

**원인:**
1. `apro_waypoint_follower/pure_pursuit.py:find_lookahead_point_on_path` 는 항상 forward walk → lookahead 가 robot 진행 반대 방향
2. `compute_angular_velocity` omega 부호가 reverse 시 잘못된 방향 → robot 이 path 에서 멀어짐
3. 추가로 pure_pursuit 곡선 주행 자체가 페어 그리퍼 메커니즘 (직진/후진/페어 중점 회전 3-mode 만 가능) 과 충돌

**임시 조치:** `cross_track_error_threshold: 0.5` 로 발산 정지. 0.5m 넘어가면 STATE_STOPPED_DEVIATION → 페어 stop.

**근본 해결:** 컨트롤러 재설계 — **팀 합의 보류 중** (2026-05-19 기준).
옵션:
- A. apro_waypoint_follower 를 3-mode 로 재작성
- B. sim_pair_controller (3-mode) 를 robot/src 로 promote
- C. 페어 전용 컨트롤러 신설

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

### 2026-05-17~18 — Task 5: 페어 3-mode 컨트롤러 + 풀맵 + 그리퍼 + MQTT 통합 초기

- **결정: 페어 3-mode 자체 컨트롤러 (sim_pair_controller)**
  - 페어 그리퍼 메커니즘은 FORWARD/REVERSE/ROTATE-around-midpoint 3개만 가능
  - develop 의 apro_waypoint_follower (pure_pursuit 곡선) 는 메커니즘 위반
  - sim_pair_controller.py 자체 구현 (현대위아 컨셉)
  - **2026-05-19 에 이 결정 재논의** (아래 Task 6 참조)

- **결정: 풀맵 (C=7) world**
  - scripts/generate_parking_world.py 가 backend/apro/graph/builder.py 좌표 공식 복제
  - 28 슬롯 + 51 AprilTag + standby/entry/exit zone
  - parking_full.sdf 생성 — spawn_pair.launch 가 사용

- **결정: 그리퍼 4 prong 구조**
  - 현대위아 사진 매칭 — 측면 중앙 서보 × 2 prong = 좌/우 각 2개 prong 동시 swing
  - URDF: 4 모서리 pivot, stowed 시 안쪽 접힘 (사이드 바 모양), extended 시 측면 90° swing
  - cradle finger 2개 (휠 앞뒤 받침)

- **결정: kinematic_attach delay**
  - LIFT 명령 즉시 attach 아닌 그리퍼 모션 완료 후 (default 1.5s) attach
  - `attach_delay_sec` param

- **결정: /lift_cmd Bool 마이그레이션**
  - VDA5050 호환 — String("lift"/"lower") → Bool(true/false)
  - apro_mqtt_bridge 의 발행 타입과 일치

- **결정: MQTT bridge launch 통합**
  - spawn_pair.launch 에 apro_mqtt_bridge 의 mqtt_client_node 추가
  - VDA5050 order MQTT → /follower/path / /lift_cmd Bool 변환 후 sim 노드 전달

- **결정: sim_pair_controller path.reverse 존중**
  - msg.reverse=True 시 target_yaw +π flip, vx 음수
  - 기존 threshold REVERSE 제거 (infinite loop 버그)

### 2026-05-19 — Task 6: BE 통합 + 풀스택 사이클 + 컨트롤러 결정 보류

- **환경 셋업 (시연 PC 옮긴 후)**
  - WSL2 Ubuntu-24.04 + ROS2 Jazzy + Gazebo Harmonic 설치 (Step 1~8)
  - **결정: 워크스페이스를 ~/ 에 두기** — /mnt/c (WSL DrvFs) 에서 CMake configure_file EPERM 발생.
    `git clone https://lab.ssafy.com/s14-final/S14P31A109.git ~/` 로 정석 패턴.
  - `paho-mqtt` 추가 의존: `sudo apt install -y python3-paho-mqtt`

- **결정: BE PARKING_COLS 1 → 7** (backend/apro/graph/builder.py)
  - 시뮬 풀맵 (parking_full.sdf, 28 슬롯) 과 일치
  - 머지 후 EC2 DB truncate + BE restart → seed 가 28 슬롯 자동 생성

- **막힘 1 (BE 버그): ENTRY/STANDBY/EXIT_NODE 잘못된 formula**
  - 증상: /parking/entry 호출 → BE 가 만든 task 11 path 가 P4 슬롯 부근 (entry 와 무관)
  - 진단: `path_service.py:18 ENTRY_NODE = 6 * PARKING_COLS + 3` 형식이
          builder.py 의 상수 (ENTRY_ID=3, STANDBY_ID=6, EXIT_ID=9) 와 불일치
  - 해결: path_service.py 에서 builder 상수 import 후 그대로 할당
  - 영향: C=1 demo 모드에서도 같은 버그였을 거 (실로봇도 영향). 다만 실로봇 검증이 한 번도 풀스택으로 안 됐던 듯
  - 교훈: 상수의 SoT 한 군데 (builder.py) 만 두고 다른 모듈은 import

- **막힘 2: EC2 Lightsail SG 1883 미허용**
  - 증상: 외부 PC 에서 `Test-NetConnection k14a109.p.ssafy.io -Port 1883` 가 timeout
  - 원인: AWS Lightsail 의 firewall 이 1883 inbound 막힘
  - 권한 없음: instance role (AmazonLightsailInstanceRole) 은 instance metadata 권한만, Lightsail firewall 변경 권한 없음
  - 해결 (우회): docker-compose.override.yml 에 mosquitto 추가 포트 매핑 (예: `8083:1883`).
                 SG 가 이미 열려있는 8000~8999 대역에 새 포트 노출. 시뮬 측에서 `mqtt_port:=8083` 으로 override.
  - 명령:
    ```bash
    sudo tee docker-compose.override.yml >/dev/null <<'EOF'
    services:
      mosquitto:
        ports:
          - "1883:1883"
          - "8883:8883"
          - "8083:1883"
    EOF
    sudo docker compose up -d mosquitto
    ```
  - 시뮬 launch arg: `ros2 launch apro_sim spawn_pair.launch.py mqtt_broker:=k14a109.p.ssafy.io mqtt_port:=8083`
  - 영구 해결: Lightsail 콘솔에서 1883 inbound 열기 (콘솔 접근 필요)

- **막힘 3: `/follower/path` QoS 불일치 (incompatible DURABILITY)**
  - 증상: `[follower_node] New publisher discovered on topic '/follower/path', offering incompatible QoS`
  - 원인: follower_node 가 TRANSIENT_LOCAL 로 구독, mqtt_client_node 가 default(VOLATILE) 로 발행
  - 해결: robot/src/apro_mqtt_bridge/.../mqtt_client_node.py 의 `pub_path` 를 TRANSIENT_LOCAL 로 변경
  - MR #77 로 develop 머지

- **막힘 4: BE 가 task burst dispatch — OrderQueue 부재 의심 → 사실 있음 (stale 빌드)**
  - 증상: dispatcher 가 4 task 를 3ms 안에 burst 발행, sim 측 마지막 task 만 처리
  - 진단: develop 의 apro_mqtt_bridge 에 Task 287 OrderQueue 가 이미 구현돼 있음 (order_queue.py).
          시뮬 브랜치가 머지 안 한 옛 base 라 git pull 못 받음
  - 해결: `git merge origin/develop` 으로 시뮬 브랜치에 Task 287 commit 적용 + 시뮬 ws 재빌드
  - 교훈: develop 새 기능 흐름 놓치지 말 것. 브랜치 분기 길어지면 주기적으로 develop merge

- **막힘 5: state_aggregator agvPosition 0,0 고정**
  - 증상: BE 가 받은 sim state 의 agvPosition.positionInitialized=false, x=y=0
  - 진단: state_aggregator 가 절대 토픽 `/odom` 구독. 실로봇은 머신마다 1 로봇이라 namespace 없음.
          시뮬은 한 PC 에 2 로봇 → `/robot1/odom`, `/robot2/odom` 으로 분리 발행 → `/odom` 안 매칭
  - 해결: spawn_pair.launch 에서 mqtt_client_node 를 robot 별 2 인스턴스로 띄우고 namespace + remap 적용.
          실로봇 architecture (머신당 1 mqtt_client_node) 와 일치.
    ```python
    def _mqtt_bridge(robot_id):
        return Node(
            package='apro_mqtt_bridge', executable='mqtt_client_node',
            name='mqtt_client_node', namespace=robot_id,
            parameters=[{'robot_code': robot_id, ...}],
            remappings=[
                ('/odom',            f'/{robot_id}/odom'),
                ('/follower/status', f'/{robot_id}/follower/status'),
                ('/wheel_omega',     f'/{robot_id}/wheel_omega'),
                ('/robot_status',    f'/{robot_id}/robot_status'),
            ],
        )
    mqtt_bridge_1 = _mqtt_bridge('robot1')
    mqtt_bridge_2 = _mqtt_bridge('robot2')
    ```

- **막힘 6 (현재진행, 보류): pure_pursuit + reverse=True 무한 발산**
  - 증상: BE 가 첫 move task 를 `reverse=True` 로 발행하면 페어가 path 추종 못 하고 무한 후진/곡선
  - 진단:
    1. path 자체는 정방향 정상 (standby → entry, BE 검증 완료)
    2. spawn 위치 = path[0] 일치 (mismatch 아님)
    3. `pure_pursuit.find_lookahead_point_on_path` 는 항상 forward walk → reverse 모드에서 lookahead 가 robot 진행 반대 방향
    4. `compute_angular_velocity` 의 omega 부호가 reverse 시 잘못된 방향 → robot 이 path 에서 멀어짐
    5. cte 가 임계 초과하면 STATE_STOPPED_DEVIATION 으로 stop (현재 fail-safe)
  - 임시 조치: `cross_track_error_threshold: 0.5` 로 발산 정지 → 시연 화면 안 망가짐
  - 근본 해결: **팀 합의 대기** — pure_pursuit 자체가 페어 그리퍼 메커니즘 (곡선 X) 과 충돌.
    옵션:
    - A. apro_waypoint_follower 를 3-mode 로 재작성
    - B. sim_pair_controller (3-mode) 를 robot/src 로 promote
    - C. 페어 전용 컨트롤러 신설
  - 관련: `feedback_sim_uses_robot_code` 메모리, `project_pair_controller_decision_pending` 메모리

- **막힘 7: dispatcher 가 robot2 한테 dispatch (robot1 = offline)**
  - 증상: 시뮬 robot1 mqtt connect 했는데 BE dispatcher 가 idle 한 robot2 에 task 보냄
  - 진단:
    1. 시뮬 종료 시 LWT/disconnect 가 OFFLINE 으로 retain 발행 → BE 가 robot1=offline 으로 기록
    2. BE restart 후 connection topic 의 retain ONLINE 받기 전에 entry 호출 시 옛 상태 (offline) 그대로
  - 해결: BE restart 후 30초+ 대기 + 시뮬 connected 후 entry 호출. `get_idle_robots` 가 `robot_role='leader'` 필터라 robot1 (leader) 만 후보로 자동 선택.

- **검증 완료 / 미완 정리**
  | 항목 | 상태 |
  |---|---|
  | MQTT broker (EC2 8083) 통합 | ✅ |
  | BE 풀맵 (C=7) 배포 | ✅ |
  | OrderQueue 직렬 처리 | ✅ |
  | BE 경로 산정 (ENTRY/STANDBY/EXIT) | ✅ |
  | QoS TL 매칭 | ✅ |
  | 2 mqtt_client_node + state.agvPosition | ✅ |
  | BE → MQTT → sim 풀 사이클 트리거 | ✅ (BE entry 호출 → sim 받음) |
  | **페어 정상 운동** | ❌ (pure_pursuit + reverse 결함, 팀 결정 대기) |

---

## 시연 PC 빠른 셋업 (Task 6 이후 확정)

새 PC 에서:
```bash
# 1. WSL 환경 (Step 1~8)
# 2. ~/ 에 clone
cd ~ && git clone https://lab.ssafy.com/s14-final/S14P31A109.git
cd S14P31A109 && git checkout feat/SM-S14P31A109-297-시뮬레이터

# 3. paho-mqtt 추가 의존
sudo apt install -y python3-paho-mqtt

# 4. 심볼릭 링크 + 빌드 (Step 9)
cd simulation/ws/src
for pkg in apro_interfaces apro_waypoint_follower apro_mqtt_bridge \
           apro_pair_sync apro_lift_align apro_localization \
           apro_can_bridge apro_scan_mask apro_teleop; do
  ln -sfn ../../../robot/src/$pkg $pkg
done
cd ~/S14P31A109/simulation/ws
colcon build --symlink-install
source install/setup.bash
echo "source ~/S14P31A109/simulation/ws/install/setup.bash" >> ~/.bashrc

# 5. 시뮬 기동
ros2 launch apro_sim spawn_pair.launch.py
# 기본 broker = k14a109.p.ssafy.io:8083 (EC2 Lightsail SG 우회 포트)
# 로컬 mosquitto 쓰려면: mqtt_broker:=localhost mqtt_port:=1883
```

EC2 측 (시연 첫 부팅 또는 reseed 필요 시):
```bash
cd /var/lib/jenkins/workspace/apro-deploy
# mosquitto 8083 포트 매핑 추가 (override.yml)
sudo tee docker-compose.override.yml >/dev/null <<'EOF'
services:
  mosquitto:
    ports:
      - "1883:1883"
      - "8883:8883"
      - "8083:1883"
EOF
sudo docker compose up -d mosquitto

# DB reset + BE restart (PARKING_COLS=7 반영 + 깨끗한 task 큐)
sudo docker exec apro-postgres psql -U apro -d apro -c "
TRUNCATE robot_location_log, emergency_log, robot_task, parking_record, parking_slot, robot, apriltag RESTART IDENTITY CASCADE;
"
sudo docker compose restart backend
sleep 30
```

입차 트리거:
```bash
sudo docker exec apro-backend python -c "
import urllib.request, json
data = json.dumps({'license_plate':'12가3456'}).encode()
req = urllib.request.Request('http://localhost:8000/api/v1/parking/entry', data=data, headers={'Content-Type':'application/json'}, method='POST')
print(urllib.request.urlopen(req).read().decode())
"
```

### (다음 Task에서 채워짐)
