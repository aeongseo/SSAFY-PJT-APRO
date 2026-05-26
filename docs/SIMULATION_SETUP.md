# apro 시뮬레이션 환경 세팅 / 운영 통합 가이드

> **목적**: 시연 PC(또는 새 PC)에서 Gazebo Harmonic 기반 시뮬레이션 환경 + EC2 BE/MQTT 풀스택 통합을 1회차에 통과시키기 위한 검증된 가이드. Task 1 ~ Task 6 작업 기간에 실제로 만난 모든 함정 + 해결 절차.
>
> **검증 환경**: Windows 11 + WSL2 (Ubuntu 24.04.4 LTS) + NVIDIA driver 591.74 + RTX 4050
>
> **시연 PC 목표 환경**: Windows 11 + WSL2 (Ubuntu 24.04) + RTX 4070/Ti, RAM 32GB
>
> **연동 대상**: EC2 (Lightsail) `k14a109.p.ssafy.io` — BE / FE / mosquitto / postgres / redis
>
> **예상 소요**: 가이드 따라하면 fresh PC 기준 3~5h, 기존 PC 재셋업 30~60min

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
- EC2 broker 도달 가능 (`Test-NetConnection k14a109.p.ssafy.io -Port 8083` 가 `TcpTestSucceeded: True`)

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

## Step 9. MQTT / gz.transport Python 의존 설치

`apro_mqtt_bridge` 가 paho-mqtt, `kinematic_attach_node` 가 gz.transport Python 사용.

```bash
sudo apt install -y python3-paho-mqtt python3-gz-transport13 python3-gz-msgs10
python3 -c "import paho.mqtt.client; print('paho OK')"
python3 -c "from gz.transport13 import Node; print('gz.transport OK')"
```

`python3-gz-transport13` 없으면 `kinematic_attach_node` 가 subprocess fallback 으로 동작 (~50ms/call) — 60Hz 차량 운반에는 lag. 반드시 설치 권장.

---

## Step 10. 레포 clone (~/ ext4 네이티브 필수)

**중요:** `/mnt/c` (WSL DrvFs) 에서 colcon build 가 CMake `configure_file` EPERM 으로 실패. 시뮬 워크스페이스는 반드시 Linux 네이티브 fs (`~/`) 에 둔다 — 트러블슈팅 #1.

```bash
cd ~
git clone https://lab.ssafy.com/s14-final/S14P31A109.git
cd S14P31A109
git checkout feat/SM-S14P31A109-297-시뮬레이터
```

> Windows 측 편집기에서 코드 보고 싶으면 탐색기 주소창 `\\wsl$\Ubuntu-24.04\home\ssafy\S14P31A109` 또는 VSCode WSL Remote 사용. `/mnt/c` 안에 clone 하지 말 것.

---

## Step 11. 실로봇 패키지 심볼릭 링크 + 빌드

시뮬 워크스페이스는 `robot/src/` 의 실로봇 패키지 (메시지 정의 + waypoint follower + mqtt bridge 등) 를 그대로 공유 (단일 SoT). `simulation/.gitignore` 가 9개 패키지를 무시하므로 시연 PC 셋업 시 매번 `ln -s` 재생성.

```bash
cd ~/S14P31A109/simulation/ws/src
for pkg in apro_interfaces apro_waypoint_follower apro_mqtt_bridge \
           apro_pair_sync apro_lift_align apro_localization \
           apro_can_bridge apro_scan_mask apro_teleop; do
  ln -sfn ../../../robot/src/$pkg $pkg
done
ls -la | grep '^l'   # 9개 symlink 확인

cd ~/S14P31A109/simulation/ws
colcon build --symlink-install
source install/setup.bash
echo "source ~/S14P31A109/simulation/ws/install/setup.bash" >> ~/.bashrc
```

검증:
```bash
ros2 pkg list | grep apro_   # apro_sim + 9개 실로봇 패키지 = 10개
```

---

## Step 12. EC2 측 MQTT 외부 노출 + DB reseed (시연 PC 셋업 첫 회만)

### 12-1) Lightsail SG 우회 — 8083 포트 노출

AWS Lightsail 의 기본 firewall 이 1883 inbound 차단. 콘솔 접근 권한이 없으면 docker-compose.override.yml 에 SG 가 이미 열린 8000~8999 대역으로 추가 포트 매핑.

```bash
ssh -i K14A109T.pem ubuntu@k14a109.p.ssafy.io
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
sudo docker ps | grep mosquitto   # 0.0.0.0:8083->1883/tcp 추가 확인
```

본인 PC PowerShell:
```powershell
Test-NetConnection k14a109.p.ssafy.io -Port 8083
# TcpTestSucceeded : True
```

### 12-2) BE PARKING_COLS=7 확인 + DB reseed

`backend/apro/graph/builder.py` 의 `PARKING_COLS = 7` 가 develop 머지·배포 완료된 상태여야 시뮬 풀맵 (28 슬롯, parking_full.sdf) 과 일치.

```bash
# EC2 안에서
sudo docker exec apro-postgres psql -U apro -d apro -c "
TRUNCATE robot_location_log, emergency_log, robot_task, parking_record, parking_slot, robot, apriltag RESTART IDENTITY CASCADE;
"
sudo docker compose restart backend
sleep 30

# 28 슬롯 확인
sudo docker exec apro-backend python -c "
import urllib.request, json
d = json.loads(urllib.request.urlopen('http://localhost:8000/api/v1/slots').read())
print('total:', d['total_slots'], 'available:', d['total_available'])
"
# total: 28, available: 25 (seed 가 sample parking_record 3건 만들어 일부 슬롯 occupied — 정상)
```

---

## Step 13. 시뮬 기동 + MQTT 통합 확인

**터미널 A** (시뮬):
```bash
cd ~/S14P31A109 && git pull
cd simulation/ws
colcon build --symlink-install
source install/setup.bash
ros2 launch apro_sim spawn_pair.launch.py
# 기본 broker = k14a109.p.ssafy.io:8083 (EC2 Lightsail SG 우회 포트)
# 로컬 mosquitto 쓰려면: mqtt_broker:=localhost mqtt_port:=1883
```

기대 로그 (14초 후):
```
[robot1.mqtt_client_node] MQTT connecting: k14a109.p.ssafy.io:8083 (clientId=apro-robot1, ...)
[robot1.mqtt_client_node] MQTT connected
[robot1.mqtt_client_node] Subscribed: uagv/v2/apro/robot1/order, ...
[robot2.mqtt_client_node] MQTT connected
[robot2.mqtt_client_node] Subscribed: uagv/v2/apro/robot2/order, ...
[pair_role_publisher] PairRole published (startup auto): leader=robot1, follower=robot2
```

**EC2** — sim 측 state 가 EC2 broker 로 도달 확인:
```bash
mosquitto_sub -h localhost -p 1883 -t 'uagv/v2/apro/robot1/state' -C 1 | \
  python3 -c "import sys, json; d=json.loads(sys.stdin.read()); print('agvPosition:', d.get('agvPosition'))"
# {'x': 0.0, 'y': 0.225, 'positionInitialized': True, ...}
```

`positionInitialized: True` 면 sim ↔ EC2 broker 양방향 OK.

---

## Step 14. 풀스택 사이클 트리거 (BE → MQTT → sim)

**EC2:**
```bash
sudo docker exec apro-backend python -c "
import urllib.request, json
data = json.dumps({'license_plate':'12가3456'}).encode()
req = urllib.request.Request('http://localhost:8000/api/v1/parking/entry', data=data, headers={'Content-Type':'application/json'}, method='POST')
print(urllib.request.urlopen(req).read().decode())
"
# 200 + slot_code 응답
```

시뮬 터미널 A 로그:
```
[robot1.mqtt_client_node] Order queued: orderId=..., taskId=11, taskType=move, seq=1, pending=1
[robot1.mqtt_client_node] Dispatch → /follower/path: orderId=..., 4 waypoints, reverse=True
[robot1.mqtt_client_node] Order queued: ... seq=2, pending=1   (OrderQueue 직렬 처리)
[robot1.mqtt_client_node] Order queued: ... seq=3, pending=2
[robot1.mqtt_client_node] Order queued: ... seq=4, pending=3
[robot1.apro_waypoint_follower] New path: orderId=..., reverse=True
```

페어 실제 운동은 **트러블슈팅 #11 (pure_pursuit + reverse 결함)** 영향으로 정상 X — 팀 합의 대기 중.

---

## 트러블슈팅

### 1. `/mnt/c` 에서 colcon build EPERM (CMake configure_file)

**증상:**
```
CMake Error at .../CMakeDetermineSystem.cmake:246 (configure_file):
  Operation not permitted
CMake Error at .../rosidl_generate_interfaces.cmake:223 (message):
  Packages installing interfaces must include
  '<member_of_group>rosidl_interface_packages</member_of_group>' in their package.xml
Failed   <<< apro_interfaces [exited with code 1]
```

**원인**: `/mnt/c` (WSL DrvFs) 는 POSIX 권한 모델이 불완전해 CMake `configure_file` 이 fchmod 시 EPERM. ament_cmake 패키지 (rosidl 메시지) 가 빌드 안 됨. 마지막 `<member_of_group>` 경고는 stamp 실패의 2차 증상 (manifest 파싱 깨짐).

**해결**: `~/` (ext4 네이티브) 에 git clone. `/mnt/c` 에 있는 옛 clone 은 사용 중단. Windows 측에서 코드 봐야 하면 `\\wsl$\Ubuntu-24.04\home\ssafy\...` UNC 경로 또는 VSCode WSL Remote.

**우회책 (`build_sim.sh` rsync mirror 등) 폐기**: SoT 단일성 깨짐. ext4 clone 이 정석.

**교훈**: WSL2 + ROS2 colcon 빌드는 무조건 ext4 위에서.

---

### 2. apro_interfaces stale CMakeCache (옛 경로 잔재)

**증상**:
```
CMake Error: The current CMakeCache.txt directory .../wd/S14P31A109/.../build/apro_interfaces
is different than the directory .../S14P31A109/.../build/apro_interfaces where CMakeCache.txt was created.
CMake Error: The source directory ".../S14P31A109/.../src/apro_interfaces" does not exist.
Failed   <<< apro_interfaces [exited with code 2]
```

**원인**: 이전 빌드의 `ws/build/` 가 다른 절대 경로에서 만들어졌고, 폴더를 옮기거나 복사하면서 build 산출물이 따라옴 (`.gitignore` 가 막아도 로컬 잔존). CMakeCache.txt 의 절대 경로가 안 맞음 → interfaces 죽고 dependent 5개 Aborted.

**해결**:
```bash
cd ~/S14P31A109/simulation/ws
rm -rf build/ install/ log/
colcon build --symlink-install
```

**예방**: 워크스페이스 폴더를 옮긴 직후 `build/ install/ log/` 먼저 비우기. 다른 PC 에서 복사 시 `rsync --exclude=build` 같은 패턴.

---

### 3. WSL2 안에서 인터넷 안 됨 (apt update 실패)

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

**되돌리기**: `.wslconfig` 에서 `networkingMode=mirrored` 줄 삭제 또는 `NAT` 로 변경 → `wsl --shutdown`.

---

### 4. EC2 (Lightsail) MQTT broker 1883 외부 접근 불가

**증상:** 본인 PC PowerShell `Test-NetConnection k14a109.p.ssafy.io -Port 1883` 가 `TcpTestSucceeded: False` + `Waiting for response` 에서 멈춤. EC2 안에서는 `nc -zv localhost 1883` 정상.

**원인:** AWS Lightsail firewall 의 inbound rule 에 1883 미허용 (기본 SSH/HTTP/HTTPS 만 열림). EC2 instance role 이 `AmazonLightsailInstanceRole` 이라 instance metadata 권한만, Lightsail firewall 변경 권한 없음 (aws CLI 도 AccessDeniedException).

**해결 (콘솔 접근 없는 경우 — 우회):** docker-compose.override.yml 에 mosquitto 추가 포트 매핑 (이미 SG 열린 8000~8999 대역).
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
ssh -i K14A109T.pem -L 1883:localhost:1883 ubuntu@k14a109.p.ssafy.io
# 시뮬: mqtt_broker:=localhost (기본 port 1883)
```

> pem 키 권한 에러 (`UNPROTECTED PRIVATE KEY FILE`) 시: `chmod 600 K14A109T.pem` (Git Bash) 또는 `icacls ... /inheritance:r /grant:r "$($env:USERNAME):(R)"` (PowerShell).

---

### 5. `/follower/path` QoS incompatible DURABILITY

**증상:**
```
[follower_node] New publisher discovered on topic '/follower/path',
offering incompatible QoS. No messages will be received from it.
Last incompatible policy: DURABILITY
[mqtt_client_node] New subscription discovered on topic '/follower/path',
requesting incompatible QoS. No messages will be sent to it.
```

**원인:** follower_node 가 TRANSIENT_LOCAL (TL) 로 구독, publisher (mqtt_client_node) 가 default(VOLATILE) 로 발행. ROS QoS 호환표상 TL sub + VOLATILE pub = 매칭 X. dispatch 됐다고 BE 로그엔 떠도 sim follower 못 받음.

**해결:** robot/src 의 mqtt_client_node 의 `pub_path` 를 TL 로 변경 (이미 MR #77 머지). 시뮬 측에선 `git pull` 후 `colcon build --packages-select apro_mqtt_bridge` 로 반영.

**검증:** 위 WARN 안 뜨고 `Dispatch → /follower/path` 로그 이어서 `[robot1.apro_waypoint_follower] New path:` 가 0.5초 안에 나오면 매칭 OK.

---

### 6. state.agvPosition 이 0,0 으로 고정 (positionInitialized=false)

**증상:** mosquitto_sub 로 sim state 받으면 `agvPosition: {x:0, y:0, positionInitialized: false}` 고정. 페어가 실제로 움직여도 갱신 안 됨.

**원인:** `state_aggregator.py:46` 가 **절대 토픽 `/odom`** 구독. 실로봇은 머신마다 1 로봇이라 namespace 없어 매칭 OK. 시뮬은 한 PC 에 2 로봇 → `/robot1/odom`, `/robot2/odom` 으로 분리 발행 → `/odom` 자체 없음.

**해결:** spawn_pair.launch 에서 mqtt_client_node 를 **robot 별 2 인스턴스**로 띄우고 namespace + remap 적용. 실로봇 architecture (머신당 1 mqtt_client) 와 일치.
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

**교훈:** 시뮬은 한 PC 에 두 로봇 (namespace 분리), 실로봇은 머신당 한 로봇 (namespace X). 같은 코드를 다른 환경에서 돌리니 토픽 이름 충돌. 어댑터 책임은 sim launch 가 짊.

---

### 7. BE dispatcher 가 robot2 한테 task 보냄 (robot1=offline 잔재)

**증상:** entry 호출 후 BE 로그 `[dispatcher→mqtt] 발행 | robot=robot2`. 시뮬은 robot1 mqtt_client 만 받는데 dispatch 가 robot2 토픽 → 시뮬 아무 반응 없음.

**원인:** 시뮬 이전 종료 시 mqtt_client_node 의 LWT 또는 destroy_node 가 OFFLINE/CONNECTIONBROKEN 메시지를 `retain=True` 로 발행. BE 의 connection topic 핸들러 (`main.py:_CONNECTION_TOPIC`) 가 그걸 받아 robot1.status='offline' 으로 기록. BE restart 후 connection topic retain ONLINE 받기 전에 entry 호출하면 옛 상태 (offline) 그대로 → idle 인 robot2 선택.

**해결:** 시뮬 켜져있는 상태에서 BE restart 후 **30초 이상 대기**. mqtt_client_node 가 connect → ONLINE retain 발행 → BE 가 robot1=idle 갱신. 그 후 entry 호출.

**검증:**
```bash
sudo docker exec apro-postgres psql -U apro -d apro -c "SELECT robot_code, status FROM robot;"
```
robot1=idle 확인 후 entry 호출. `get_idle_robots` 가 `robot_role='leader'` 필터라 robot1 (leader) 만 후보 → 자동 선택.

**임시 강제 보정** (잔재 OFFLINE 못 풀릴 때):
```bash
sudo docker exec apro-postgres psql -U apro -d apro -c "
UPDATE robot SET status='idle'     WHERE robot_code='robot1';
UPDATE robot SET status='charging' WHERE robot_code='robot2';
"
```

---

### 8. BE `ENTRY_NODE / STANDBY_NODE / EXIT_NODE` 잘못된 formula

**증상**: /parking/entry 호출 → 200 응답에 slot 배정됐는데 BE 가 만든 task 11 (move→entry) 의 path 가 standby (0,0) 가 아닌 P4 슬롯 부근 노드들로 시작:
```
 11 | move | [{"apriltag_id": 46, "pos_x": -2.575, "pos_y": -3.475},
              {"apriltag_id": 45, "pos_x": -3.075, "pos_y": -3.475}]
```

**원인**: `backend/apro/services/path_service.py:18` 가 자체 formula 사용:
```python
ENTRY_NODE   = 6 * PARKING_COLS + 3   # C=7 → 45 (실제 entry id 는 3)
STANDBY_NODE = 6 * PARKING_COLS + 4   # C=7 → 46 (실제 standby id 는 6)
EXIT_NODE    = 6 * PARKING_COLS + 6   # C=7 → 48
```
`builder.py:94` 에 `ENTRY_ID = 3`, `STANDBY_ID = 6`, `EXIT_ID = 9` 가 SoT 인데 path_service 가 별도 식 → 잘못된 ID. P4-4 의 apriltag_id 가 우연히 45 라 path 가 P4 부근 슬롯끼리 잇는 어이없는 결과.

**해결**: builder 상수 import 후 그대로 할당.
```python
from graph.builder import ENTRY_ID, EXIT_ID, PARKING_COLS, STANDBY_ID
ENTRY_NODE   = ENTRY_ID
STANDBY_NODE = STANDBY_ID
EXIT_NODE    = EXIT_ID
```

**영향**: C=1 demo 모드에서도 같은 버그였을 거 (실로봇도 영향). 다만 BE 단위 테스트나 직접 `mosquitto_pub` 검증으로는 안 드러나고 풀스택 entry 까지 가야 보이는 케이스. 그 동안 실로봇 검증이 풀스택까지 안 됐던 것.

**교훈**: 상수의 SoT 한 군데 (builder.py) 만 두고 다른 모듈은 import. 같은 값을 두 번 계산하지 말 것.

---

### 9. BE 가 task 4개 burst dispatch — OrderQueue 부재 의심 → 사실 있음 (stale 빌드)

**증상**: dispatcher 가 4 task (move/lift/move/lower) 를 3ms 안에 burst 발행. sim 측이 마지막 task 만 처리하고 이전 task overwrite.
```
[dispatcher→mqtt] 발행 | robot=robot1 task_id=11 type=move  seq=1 hid=0
[dispatcher→mqtt] 발행 | robot=robot1 task_id=12 type=lift  seq=2 hid=1
[dispatcher→mqtt] 발행 | robot=robot1 task_id=13 type=move  seq=3 hid=2
[dispatcher→mqtt] 발행 | robot=robot1 task_id=14 type=lower seq=4 hid=3
```

**진단**: develop 의 apro_mqtt_bridge 에 **Task 287 OrderQueue** 가 이미 구현돼 있음 (`order_queue.py`). `_dispatch_next` 가 in_flight 1개씩 처리, FollowerStatus.STATE_ARRIVED 받으면 다음 dispatch. 시뮬 브랜치가 머지 안 한 옛 base 라 git pull 못 받음 + 시뮬 측 빌드 산출물이 옛 binary 잔존.

**해결**:
```bash
cd ~/S14P31A109
git fetch origin
git merge origin/develop    # Task 287 commit 가져옴
ls robot/src/apro_mqtt_bridge/apro_mqtt_bridge/order_queue.py   # 존재 확인

cd simulation/ws
rm -rf build/apro_mqtt_bridge install/apro_mqtt_bridge
colcon build --symlink-install --packages-select apro_mqtt_bridge
```

**교훈**: develop 새 기능 흐름 놓치지 말 것. 브랜치 분기 길어지면 주기적으로 `git merge origin/develop`.

---

### 10. 시뮬 켜자마자 페어가 즉시 움직임 (entry 안 호출했는데)

**증상:** spawn_pair.launch 기동만 했는데 페어가 출발. 옛 task 잔재.

**원인:** BE 에 이전 사이클의 pending task 가 남아있어 dispatcher 가 시뮬 connect 하자마자 옛 order 재dispatch.

**해결:** EC2 에서 pending task 정리.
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

---

### 11. 페어가 무한 후진/곡선 — pure_pursuit + reverse 결함 (팀 합의 보류)

**증상:** BE 가 첫 move task 를 `reverse=True` 로 발행하면 페어가 path 추종 못 하고 무한 후진 또는 곡선 주행. CTE 가 임계 초과하면 STATE_STOPPED_DEVIATION 으로 정지하지만 사이클 진행 X.

**원인 (두 가지가 겹침):**
1. **pure_pursuit + reverse 결합 버그** — `pure_pursuit.py:find_lookahead_point_on_path` 는 항상 forward walk. reverse 모드에서 lookahead 점은 path 의 정방향 점이라 vehicle 이 -vx 로 가면 lookahead 에서 영원히 멀어짐 → 무한 후진.
2. **pure_pursuit ↔ 페어 메커니즘 충돌** — 페어 그리퍼 결합 시 물리적으로 FORWARD/REVERSE/ROTATE-around-midpoint 3 모드만 가능 (곡선 X). pure_pursuit 의 부드러운 곡선 omega 발산.

**임시 조치 (시연 화면 보호):** `cross_track_error_threshold: 0.5` 로 발산 정지.

**근본 해결:** 컨트롤러 재설계 — **팀 합의 보류 중** (2026-05-19 기준). 옵션:
- A. `apro_waypoint_follower` 를 3-mode 로 재작성
- B. `sim_pair_controller` (3-mode) 를 robot/src 로 promote
- C. 페어 전용 컨트롤러 신설

**참고**: `follower.launch.py` 단독 테스트는 single robot + `reverse=False` forward path 범위만 검증. 페어 + reverse + BE 풀 사이클은 미검증 영역이었던 것이 시뮬 통합에서 드러남.

---

### 12. follower_node 가 path 받자마자 STATE_STOPPED_DEVIATION

**증상**: BE entry 호출 → MQTT path 수신 → 0.1초 안에:
```
[follower_node] New path: order_id=..., 4 waypoints, reverse=True
[follower_node] State: 1 -> 3 (cross-track error 4.325m exceeds 1.00m)
```

**원인**: follower_node 가 path 받자마자 `path_cross_track_error(pair_center, waypoints_xy)` 검사. BE 가 보내는 path 의 첫 waypoint 는 robot 의 현재 위치가 아니라 **첫 목적지 노드** (예: standby (0,0) → entry (0, 0.875) 인 경우 path 가 entry 부터 시작 가능). robot 이 path 라인에서 4m 떨어져 있어 CTE > 임계.

**해결**: `cross_track_error_threshold` 임계를 시뮬용으로 완화 (예: 0.3 → 1.0 또는 10.0). spawn_pair.launch 의 follower_node param:
```python
'cross_track_error_threshold': 10.0,   # BE path 가 standby 외 노드부터 시작 케이스 수용
```

**근본 해결**: follower_node 가 "path 진입 (on-path) 전엔 CTE 검사 skip" 으로직 추가, 또는 BE 가 path 첫 노드에 robot 현재 위치 포함. 둘 다 별도 ADR.

---

### 13. /lift_cmd 그리퍼 닫힘 즉시 차량 attach (시각 검증 불가)

**증상**: LIFT 명령 발행 즉시 (그리퍼 닫히기 전에) 차량이 페어와 함께 움직임. 그리퍼 swing 모션을 시각적으로 확인 불가.

**원인**: `kinematic_attach_node._on_cmd` 가 LIFT 받자마자 `self.attached = True` 로 설정. 그리퍼 모션 (JointPositionController PID swing) 은 0.5~1s 걸리는데 그 전에 attach.

**해결**: `attach_delay_sec` 파라미터 (default 1.5s) — LIFT 명령 → 1.5초 대기 → attach. `_tick` 에서 `pending_attach_until` 체크.
```python
# spawn_pair.launch 의 kinematic_attach_node 파라미터
parameters=[{
    ...
    'attach_delay_sec': 1.5,
}]
```

---

### 14. JointPositionController joint 가 cmd 받아도 안 움직임

**증상**: gripper_control_node 가 `/robot1/left_gripper_cmd` 로 π/2 발행. `gz topic -e` 로 보면 메시지 도달. 그런데 그리퍼 joint position 이 1e-8 수준 (사실상 0) 그대로.

**진단**:
1. `gz topic -i -t /robot1/left_gripper_cmd` 로 plugin subscriber 등록 확인 (등록은 됨)
2. default 토픽으로 직접 발행해도 안 움직임 → ROS 브릿지 문제 아님, plugin/joint 문제

**원인**: URDF 의 inertial 이 link 원점 (joint pivot) 에 정의, 실제 mass 분포는 link 의 box 중심 (offset). Parallel-axis 보정 누락 + collision 미정의 → Gazebo 가 link 를 disabled 처리할 가능성.

**해결** (`urdf/gripper.xacro` 의 swing arm 매크로):
- `<inertial>` 의 `<origin>` 을 box 중심으로 명시
- `<collision>` 추가 (visual 과 동일 box)
- damping/friction 최소화 (`damping="0.01" friction="0.0"`)
- JointPositionController PID p_gain 100 → 500, cmd_max 10 → 50

---

### 15. `ros2 topic pub --once` 의 discovery race

**증상**: `ros2 topic pub --once /lift_cmd std_msgs/msg/Bool "{data: true}"` 하면 gripper_control_node 는 로그를 찍는데 kinematic_attach_node 는 메시지 못 받음 (LIFT 명령 무시).

**원인**: `--once` 는 publisher 등록 직후 메시지 한 번 발행 후 즉시 종료. ROS2 discovery 가 모든 subscriber 매칭 완료하기 전에 publisher 사라짐 → 한쪽만 받는 race.

**해결**: `--rate` 로 publisher 살아있게 유지.
```bash
ros2 topic pub --rate 1 /lift_cmd std_msgs/msg/Bool "{data: true}"
# 3~4초 후 Ctrl+C
```

**예방**: BE 가 발행하는 path/lift 토픽은 TRANSIENT_LOCAL QoS 로 late-join 대응 (이미 트러블슈팅 #5 에서 적용).

---

### 16. `/estop_cmd` 시뮬에서 동작 안 함

**증상**: FE 에서 estop 버튼 누름 → BE → MQTT instantAction → mqtt_client_node 가 `/estop_cmd Bool(True)` 발행. 그러나 Gazebo 페어는 안 멈춤.

**원인**: 실로봇의 `apro_can_bridge` 가 `/estop_cmd` 구독 → CAN 0x120 EMERGENCY → 모터 정지. 시뮬은 **`/estop_cmd` 구독 노드 0개**.

**상태**: 시연 시나리오에 estop 미포함이면 그대로 무시 가능. 시각적 정지 필요하면 컨트롤러 재설계 ticket 에 묶어 처리 (follower_node 가 `/estop_cmd` 구독해서 자기 cmd_vel 0 발행하면 sim/실로봇 둘 다 자동 적용).

---

### 17. PairRole 발행 시점 — `auto_publish_on_start` 옵션

**증상**: 시뮬 켜져도 페어가 leader/follower 관계 활성화 안 됨. `apro_pair_follower` 가 follower 모드 안 들어가서 robot2 가 leader 추종 안 함.

**원인**: 기본 `pair_role_publisher` 는 `/lift_cmd` Bool(True) 트리거에서만 PairRole 발행. 시뮬 시작 시점엔 LIFT 명령 없어서 PairRole 미발행.

**해결**: `auto_publish_on_start: True` 파라미터로 시뮬 시작 2초 후 자동 발행.
```python
pair_role = Node(
    package='apro_sim', executable='pair_role_publisher',
    parameters=[{
        'pair_id': 'pair1',
        'leader_id': 'robot1',
        'follower_id': 'robot2',
        'auto_publish_on_start': True,
        ...
    }],
)
```

기대 로그: `[pair_role_publisher] PairRole published (startup auto): leader=robot1, follower=robot2`

---

### 18. MQTT broker retain 메시지 잔재

**증상:** mosquitto_sub 로 connection 또는 state 받으면 옛 시뮬 종료 시점 메시지 (OFFLINE 등) 그대로.

**원인:** mqtt_client_node 가 `retain=True` 로 발행. 새 메시지 안 오면 broker 가 retain 된 옛 거 계속 전달.

**해결 (특정 토픽 retain 제거):**
```bash
mosquitto_pub -h localhost -p 1883 -t 'uagv/v2/apro/robot1/connection' -r -n
mosquitto_pub -h localhost -p 1883 -t 'uagv/v2/apro/robot1/state' -r -n
# robot2 도 동일
```
(`-r -n` = empty retain payload = retain 슬롯 클리어)

---

### 19. 브랜치 이름 변경 후 로컬 tracking ref 잔존

**증상**: 시연 PC 에서 `git pull` 했는데:
```
Your configuration specifies to merge with the ref 'refs/heads/feat/SM-S14P41A109-297-시뮬레이터'
from the remote, but no such ref was fetched.
Already up to date.
```
`order_queue.py` 없음 (옛 commit 상태 그대로).

**원인**: 원격에서 브랜치 이름 typo fix (P41 → P31) 했지만 로컬은 옛 이름 tracking. `git pull` 이 옛 ref 찾으려다 실패하고 "Already up to date" 만 출력.

**해결**:
```bash
cd ~/S14P31A109
git branch --show-current     # 현재 옛 이름인지 확인
git checkout feat/SM-S14P31A109-297-시뮬레이터    # 새 이름 (원격에서 fetch 됨)
git branch -D feat/SM-S14P41A109-297-시뮬레이터 2>/dev/null
git pull
git log --oneline -5          # develop 머지 commit 보여야 정상
```

---

### 20. apro_interfaces 빌드 후 다른 패키지 entry_points 못 찾음

**증상**: `colcon build` 통과했는데 `ros2 run apro_sim sim_pair_controller` 가 `Package 'apro_sim' not found` 또는 entry_point error.

**원인**: 새 entry_point 추가 후 build 만 했고 `install/setup.bash` re-source 안 함. 또는 ament_python 의 console_scripts 가 install 단계에서 stale.

**해결**:
```bash
cd ~/S14P31A109/simulation/ws
rm -rf build/apro_sim install/apro_sim
colcon build --symlink-install --packages-select apro_sim
source install/setup.bash
ros2 pkg executables apro_sim   # entry_point 목록 재확인
```

---

### 21. Gazebo 창이 안 뜨거나 검정 화면

- WSLg 자체 문제: Windows 측에서 `wsl --update`
- GPU 패스스루: `nvidia-smi` 가 WSL 안에서 작동하는지 확인 (`ls /usr/lib/wsl/lib/` 에 nvidia 라이브러리 보여야 함)
- 환경변수: `echo $DISPLAY` 가 `:0` 같은 값으로 설정돼 있는지

---

### 22. ros2 daemon "context is invalid"

**증상**: ros2 명령마다 `failed to create timer/publisher, context is not valid` 또는 토픽 목록 안 보임.

**원인**: 시뮬 비정상 종료 잔재 또는 /clock 스트림 끊김으로 daemon 캐시 stale.

**해결**:
```bash
ros2 daemon stop && ros2 daemon start
# 또는 더 깊게:
wsl.exe --shutdown   # WSL 안에선 `wsl` 다른 명령이라 .exe 필수
wsl -d Ubuntu-24.04
```

---

### 23. sudo 비밀번호 모를 때

git bash 또는 PowerShell:
```bash
wsl -d Ubuntu-24.04 -u root
passwd ssafy
exit
```

---

### 24. Docker Desktop 이 자꾸 Ubuntu-24.04 통합 시도

Docker Desktop > Settings > Resources > WSL Integration > Ubuntu-24.04 토글 OFF. 시뮬엔 Docker 안 쓰니 OFF 가 안전.

---

### 25. glb mesh URI 해석 — `package://` 미지원

**증상:**
```
[GUI] [Err] [SystemPaths.cc:526] Could not resolve file [package://apro_sim/meshes/ioniq5.glb]
[GUI] [Err] [MeshManager.cc:211] Unable to find file
```

**원인:** `package://` 는 ROS 스킴. Gazebo 의 `<mesh><uri>` 는 ROS resolver 가 아니므로 해석 못함.

**해결:** SDF 가 install/share/apro_sim/worlds/ 에 위치하므로 **상대경로** `../meshes/xxx.glb` 로 변경. SDF 파일 기준 디렉토리에서 찾음.

`GZ_SIM_RESOURCE_PATH` 환경변수도 launch 에서 share 경로 추가 권장 (다른 형식의 URI 대비):
```python
AppendEnvironmentVariable(
    name='GZ_SIM_RESOURCE_PATH',
    value=os.path.dirname(pkg_apro_sim),
),
```

---

### 26. glb mesh 자연 단위 / scale 계산 (raw bbox vs world bbox)

**증상:** 여러 glb 차량 import 시 어떤 건 정상 크기, 어떤 건 맵 전체를 덮을 만큼 거대하거나 점처럼 작음.

**원인:** glb 의 mesh accessor min/max (raw bbox) 와 실제 world bbox 가 다름. glTF 의 node 계층에 `scale` transform 이 있어 raw bbox 에 적용돼야 함.

**예시 (실측):**
| Mesh | raw bbox (long axis) | node transform 적용 후 (world bbox) |
|---|---|---|
| ioniq5 | 4.66 | 4.66 (transform 없음) |
| ev6 | 191.66 | 191.66 (cm 단위 추정) |
| gv70 | 0.047 | 0.047 (매우 작은 단위) |
| model_3 | 5.57 | 525.8 (node scale ~100배 적용) |

**해결:** scale 계산 시 raw 가 아닌 **world bbox** 사용. Python 스크립트로 node hierarchy 따라가며 transform 적용:
```python
# 핵심 — gltf scene → node[i].matrix (또는 TRS) → mesh.primitive.POSITION 의 min/max 8 corner 변환
def visit(idx, parent_mat):
    M = mat_mul(parent_mat, local_trs(node[idx]))
    for prim in mesh.primitives:
        for corner in 8_corners(POSITION.min, POSITION.max):
            world_bbox.update(M @ corner)
```

**시뮬 측 결과**: 각 mesh 별 다른 scale 값 (`car.sdf` scale=0.150, `car_ev6.sdf` scale=0.00365, `car_gv70.sdf` scale=14.9, `car_model3.sdf` scale=0.00133) — 모두 ~0.70m 길이 통일.

---

### 27. kinematic_attach 의 `/cars/registry` merge — entry car 보존

**증상:** 다수 차량 동적 spawn 후 페어가 lift 호출해도 entry car 가 attach 안 됨.

**원인:** `kinematic_attach_node` 가 `/cars/registry` 토픽 수신 시 `self.cars` 를 **통째 교체** → launch param 으로 초기 등록된 entry `car` (이름 'car', 좌표 (0, 0.875)) 가 사라짐 → lift 시 매칭 후보에서 빠짐.

**해결:** registry 수신 시 **merge** (통째 교체 X):
```python
def _on_registry(self, msg):
    for c in data.get('cars', []):
        self.cars[c['name']] = [c['x'], c['y']]  # 기존 entry car 보존
```

---

### 28. ROS2 launch 의 빈 list 파라미터 type 추론 실패

**증상:**
```
[ERROR] [launch]: Caught exception: Expected 'value' to be one of
[float/int/str/bool/bytes], but got '()' of type '<class 'tuple'>'
```
→ 노드 다 죽고 Gazebo 도 SIGTERM 으로 종료.

**원인:** launch param 에 빈 list `[]` 전달 시 ROS2 가 type 추론 못해 tuple `()` 로 변환 시도 → 실패.

**해결:** **placeholder 값** 으로 비어있지 않게 유지:
```python
parameters=[{
    'tesla_apriltag_ids': [-1],   # 빈 리스트 대신 매칭 안 되는 placeholder
}]
```

---

### 29. glb metallic-roughness texture extraction 에러

**증상:**
```
[GUI] [Err] [Image.cc:835] Failed to extract channel data for input channel: 2
[GUI] [Err] [AssimpLoader.cc:599] Unable to extract channel data when splitting metallic roughness map
```

**원인:** Gazebo Harmonic 의 assimp loader 가 일부 glb 의 packed metallic-roughness texture 분리 못 함. Sketchfab 등에서 받은 lowpoly 모델 흔함.

**영향:** **무해** — geometry 는 정상 로드, texture 만 누락 (단색/기본색으로 보임). Crash 아님.

**대응:** 무시 가능. 시각 품질 우선이면 Blender 로 texture simplify 후 re-export.

---

### 30. 시뮬 2배속 — Gazebo RTF 안 올라감

**증상:** `<real_time_factor>2.0</real_time_factor>` SDF 명시해도 Gazebo GUI 의 Real Time Factor 가 1.0 이상 안 올라감.

**원인 가능성:**
1. **CPU 한계** — Gazebo 가 2배 속도의 physics step 을 wall time 안에 못 끝냄. RTF 는 cap 일 뿐, 강제 가속 아님.
2. **install/share 의 SDF 가 stale** — rebuild 안 한 경우 옛 1.0 유지.
3. **physics 블록 위치** — `<world>` 직속, plugin 전에 와야 함.

**시도해본 설정 (CPU 부족하면 효과 X):**
```xml
<physics name="2x" type="ignored">
  <max_step_size>0.002</max_step_size>
  <real_time_factor>2.0</real_time_factor>
  <real_time_update_rate>1000</real_time_update_rate>
</physics>
```

**대안 (보장 X — 컨트롤러 발산 가능):**
- follower_node 의 `target_linear_velocity` 0.2 → 0.4
- `rotation_omega` 0.5 → 1.0
- cte 임계 (0.5m) 발산 빈발 → 시연 안정성 떨어짐

**시연 권장:** Gazebo GUI 의 **재생 속도 슬라이더** 수동 조작. SDF/launch 안 건드림.

---

### 31. FE 로봇 heading ±π 경계에서 한바퀴 회전 visual artifact

**증상:** FE 맵에 로봇 마커가 heading 이 +179° → -179° 점프 시 358° 회전 (실제로는 2° 변화).

**원인:** 서버 `state.agvPosition.theta` 가 `atan2` 기반이라 ±π 로 wrap. FE 의 CSS `transition: transform 300ms` 가 두 deg 사이 shortest path 가 아닌 numeric 직접 보간 → 큰 점프 시 한 바퀴 돔.

**시뮬/실로봇 영향:** **없음** — sim follower_node 는 yaw 정상 처리 (`_normalize_angle`). 순전히 FE rendering 측 visualization artifact.

**해결 (FE 측):** `RobotMarker.tsx` 에서 useRef 누적 unwrap:
```typescript
const prevRawRef = useRef(rawDeg);
const continuousRef = useRef(rawDeg);
const [deg, setDeg] = useState(rawDeg);
useEffect(() => {
  let delta = rawDeg - prevRawRef.current;
  while (delta > 180) delta -= 360;
  while (delta < -180) delta += 360;
  continuousRef.current += delta;
  prevRawRef.current = rawDeg;
  setDeg(continuousRef.current);
}, [rawDeg]);
// transform 에서 deg (연속) 사용
```

---

### 32. 다수 차량 spawn + distance matching attach

**구조:** `car_spawner` 노드가 시뮬 시작 시 정해진 apriltag 슬롯에 차량 spawn → `/cars/registry` (latched JSON) 발행 → `kinematic_attach_node` 가 subscribe 해서 cars 맵 갱신.

**attach 동작:** lift_cmd=True 수신 시:
1. 페어 midpoint 계산 ((leader+follower)/2)
2. `self.cars` 의 모든 차량 위치와 거리 계산
3. **임계 (`attach_max_distance=0.5m`) 안 가장 가까운 차량** 선택
4. 그 차량을 `attached_car` 로 set, 이후 set_pose 로 페어와 동기 운반

lower 시 attach 해제 + 현재 위치를 cars 맵에 갱신 (다음 attach 후보로 유지).

**파라미터 (launch):**
- `allowed_apriltag_ids`: spawn 할 슬롯 apriltag list
- `ioniq_apriltag_ids`: Ioniq 5 강제 (나머지는 random_sdfs 에서 랜덤)
- `tesla_apriltag_ids`: Tesla 강제 (빈 list 시 `[-1]` placeholder)
- `rotated_apriltag_ids`: yaw + π (P2/P4 행 차량 통로 방향 향함)

**slot_code → 좌표:** `car_spawner.py` 가 builder.py 의 상수 미러 (`SLOT_COL_GAP_M`, `CX_ZX_GAP_M`, `P_AISLE_GAP_M` 등) 로 자체 계산. BE REST 호출 의존성 없음 (시뮬 빠른 startup).

---

### 33. model_3 차량 mesh — interior 가 visible 해 z 보정 필요

**증상:** model_3 (Tesla) mesh 가 interior detail (windshield, 대시보드, navigation 화면) 포함 → SDF visual pose z=-0.14 (다른 mesh 동일) 적용 시 차량이 지면에 묻혀 보이는 인테리어 시점 발생.

**해결:** `car_model3.sdf` 의 visual pose z 만 살짝 위로:
```xml
<visual name="body">
  <pose>0 0 -0.10 1.5707963 0 -1.5707963</pose>  <!-- -0.14 → -0.10 -->
```
다른 차종은 그대로 유지.

---

### 34. 차량 spawn 시 슬롯 방향 정렬 (Y 축 vs X 축)

**증상:** 차량을 default yaw 로 spawn 하면 X 축 방향 (entry car 와 같은 방향). 사전 주차 차량이 슬롯 (Y 축 깊이) 과 90° 어긋남.

**해결:** 사전 주차 차량은 `gz_sim create -Y π/2` 로 spawn (Y 축 정렬). P2/P4 행은 통로가 반대쪽이라 `-Y π/2 + π = -π/2` (180° 회전). `car_spawner` 가 `rotated_apriltag_ids` 리스트 기반 자동 처리.

| 행 | yaw |
|---|---|
| P1, P3 | +π/2 (통로 Aisle1/Aisle2 향함) |
| P2, P4 | -π/2 (반대 통로 향함) |
| entry car (X 축) | 0 (그대로 — 입차 진입 방향 X) |

---

### 35. 페어가 이전 cycle 슬롯에 남아 있는데 새 entry task 받음 → 시작부터 발산

**증상:** 새 입차 호출 시 첫 task 에서 즉시 `cross-track error 3.200m` → STOPPED_DEVIATION.

**원인:** 이전 cycle 끝나고 페어가 슬롯 (예: P2-4 -3.08, -0.88) 에 남아 있는데 BE 는 페어가 standby (0, 0) 에 있다고 가정 후 path 발행. 페어가 path 시작점 (entry/standby 부근) 에서 3m 이상 떨어져 있어 cte 즉시 초과.

**해결:**
- EC2: DB truncate + BE restart → robot_task / record 정리, `robot.current_node_id` 초기화
- 시뮬: WSL 에서 launch 종료 후 재시작 → 페어 standby 좌표로 spawn
- 둘 다 깨끗하게 한 후 입차 호출

페어를 standby 로 강제 복귀시키려면 BE 의 `_try_return_to_standby` 가 lower 후 자동 발행 — 이전 cycle 의 마지막 lower task 이 done 으로 마킹돼야 작동.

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
| paho-mqtt | python3-paho-mqtt apt |
| gz.transport | python3-gz-transport13 apt |
| EC2 MQTT broker | mosquitto-2 (eclipse-mosquitto:2 docker) |

---

## 진행 로그 (Task 단위)

### 2026-05-17 — Task 1: 워크스페이스 초기 구조

- **환경 검증 (작업 PC)**: 디스크 955GB / RAM 15GB / RTX 4050 6GB
- **막힘 1: WSL2 인터넷 안 됨 (모바일 핫스팟)** — mirrored networking 또는 와이파이 전환 (트러블슈팅 #3)
- **막힘 2: sudo 비밀번호** — `wsl -u root passwd ssafy` (트러블슈팅 #23)
- **결정**: 작업 위치 = `/simulation/` top-level (실로봇 `/robot/` 와 분리, RPi5 배포 시 시뮬 패키지 안 섞임)
- **결정**: 시뮬에서 비활성화하는 실로봇 패키지 — `apro_localization` (Gazebo ground truth 대체), `apro_can_bridge` (Gazebo plugin 직접 발행)
- **빌드 검증**: `Summary: 1 package finished [15.1s]` 통과

### 2026-05-17 — Task 2: 로봇 URDF + Gazebo spawn

- **결정 (재논의)**: 그리퍼 = 현대위아 4-prong (좌앞/좌뒤/우앞/우뒤). Task 5 에서 모서리 브래킷 구조로 발전
- **막힘 1: `robot_description` YAML 파싱 에러** — `Command(['xacro', path])` 결과를 `ParameterValue(..., value_type=str)` 로 명시
- **막힘 2: cmd_vel 정지 안 됨** — MecanumDrive plugin 은 last-value-wins. 정지 시 `linear.x=0.0` 한 번 발행
- **막힘 3 (Task 4로 이월): 메카넘 사선** — cylinder 휠은 45° 롤러 없어 측방 추진력 0. VelocityControl plugin 으로 교체
- **검증**: 전진 ✓, 회전 ✓, 사선 ✗

### 2026-05-17 — Task 3: 주차장 world + 차량 + 그리퍼 attach

- **결정**: 시연 단순화 — 차량은 시작 시 로봇 위에 결합 spawn. "잡으러 진입" 단계 시각화 생략 (시연 임팩트는 운반/하차)
- **막힘 1: car.sdf 의 SDF 파싱 에러** — `${...}` xacro 표현식 → plain 숫자. SDF 와 xacro 는 별개 파서
- **막힘 2: DetachableJoint 가 `base_link` 못 찾음** — URDF→SDF 변환 시 fixed joint collapse 로 base_link 가 base_footprint 에 흡수. plugin parameter 에 `base_footprint` 사용 (`gz model -m <name>` 으로 link 확인)
- **시각 함정**: 차량이 로봇을 가림 — Entity Tree 에서 car 우클릭 → Hide 또는 카메라 회전

### 2026-05-17 — Task 4: amcl_pose 브릿지 + VelocityControl + waypoint follower

- **결정**: 메카넘 사선 우회 = VelocityControl plugin (body link 에 cmd_vel 직접 적용). xacro arg `drive_mode=mecanum|velocity` 토글
- **결정**: 시뮬 코드 분리 = `robot/src/` 를 ln -s 로 끌어옴 (`.gitignore` 로 링크는 commit 제외, robot/ 가 단일 SoT)
- **막힘 1: URDF base_link 가 SDF 변환 시 흡수** — follower 의 `base_frame` 파라미터를 `base_footprint` 로 override
- **막힘 2 (핵심): Gazebo Harmonic 의 /clock 이 ROS 측에 안 흐름** — Harmonic Physics plugin 은 `/world/<name>/clock` 으로만 발행. ros_gz_bridge CLI 인자 형식은 양쪽 토픽명 동일 강제 → **YAML config 사용** (`config/bridge.yaml`) 로 `/world/parking/clock` → `/clock` 매핑
- **막힘 3: ros2 daemon "context is invalid"** — daemon 재시작 또는 `wsl.exe --shutdown` (트러블슈팅 #22)
- **검증**: `/clock` 992Hz, `/amcl_pose` 정상, `test_path_publisher shape:=forward` 로 직접 path 발행 시 ~1m 전진 ✓

### 2026-05-17~18 — Task 5: 페어 컨트롤러 + 풀맵 + 그리퍼 + MQTT 초기 통합

- **결정 (이때, 2026-05-19 에 재논의)**: 페어 3-mode 자체 컨트롤러 (`sim_pair_controller.py`) — develop 의 `apro_waypoint_follower` (pure_pursuit 곡선) 가 그리퍼 메커니즘 위반이라 판단해 별도 구현
- **결정**: 풀맵 (C=7) world — `scripts/generate_parking_world.py` 가 backend `builder.py` 좌표 공식 복제. 28 슬롯 + 51 AprilTag + standby/entry/exit zone
- **결정**: 그리퍼 4-prong 구조 (현대위아 사진 매칭) — 측면 중앙 서보 × 2 prong 동시 swing. URDF 4 모서리 pivot, stowed 시 안쪽 접힘 (사이드 바 모양), extended 시 측면 90° swing-out. cradle finger 2개 (휠 앞뒤 받침)
- **결정**: `kinematic_attach` delay (default 1.5s) — LIFT 명령 즉시 attach 아닌 그리퍼 모션 완료 대기 (트러블슈팅 #13)
- **결정**: `/lift_cmd` Bool 마이그레이션 (String → Bool, VDA5050 호환)
- **결정**: MQTT bridge launch 통합 — `apro_mqtt_bridge.mqtt_client_node` 를 spawn_pair.launch 에 추가
- **결정**: `sim_pair_controller` `path.reverse` 존중 — `target_yaw +π` flip, vx 음수. 기존 threshold REVERSE 제거 (infinite loop 버그)
- **그리퍼 시각 보정 다회 반복**: pivot 측면 중앙 → 모서리 → 다시 중앙 (사용자 피드백 따라). JointPositionController stuck 진단 + collision/inertial 추가 (트러블슈팅 #14). PID gain 100→500

### 2026-05-19 — Task 6: BE 통합 + 풀스택 사이클 + 컨트롤러 결정 보류

- **환경 셋업 (시연 PC 옮긴 후)**: WSL2 + ROS2 + Gazebo 설치 (Step 1~8). 시연 PC RTX 4070 + RAM 32GB
- **결정: 워크스페이스 ~/ 이전** — `/mnt/c` 의 CMake EPERM 으로 인해 ext4 네이티브 필수. `build_sim.sh` rsync 우회책 폐기 (SoT 단일성 깨짐). 정석 = `~/S14P31A109` git clone (트러블슈팅 #1)
- **결정: BE PARKING_COLS 1→7** (`backend/apro/graph/builder.py`) — 시뮬 풀맵과 일치. 머지 후 EC2 DB truncate + BE restart → seed 가 28 슬롯 자동 생성

- **막힘 1 (BE 버그): ENTRY/STANDBY/EXIT_NODE 잘못된 formula** — 트러블슈팅 #8. builder.py 상수 import 로 수정
- **막힘 2: EC2 Lightsail SG 1883 미허용** — 트러블슈팅 #4. docker-compose.override 로 8083 추가 매핑
- **막힘 3: `/follower/path` QoS 불일치** — 트러블슈팅 #5. mqtt_client_node 의 pub_path TL 로 변경 (MR #77)
- **막힘 4: BE 4-task burst dispatch** — 트러블슈팅 #9. Task 287 OrderQueue 이미 develop 에 있는데 시뮬 브랜치 머지 안 됨. `git merge origin/develop` 으로 해결
- **막힘 5: state_aggregator agvPosition 0,0 고정** — 트러블슈팅 #6. mqtt_client_node 2 인스턴스 + namespace + remap
- **막힘 6 (보류): pure_pursuit + reverse 무한 발산** — 트러블슈팅 #11. **팀 합의 대기**
- **막힘 7: dispatcher 가 robot2 한테 dispatch** — 트러블슈팅 #7. BE restart 후 30초+ 대기로 ONLINE retain 반영
- **막힘 8: follower_node CTE > 임계 즉시 STOPPED** — 트러블슈팅 #12. 임계 0.3 → 10.0
- **막힘 9: 브랜치 이름 변경 후 git pull 실패** — 트러블슈팅 #19. 새 브랜치명으로 checkout 후 pull
- **막힘 10: 그리퍼 동작이 시각적으로 안 보임** — 트러블슈팅 #14. inertial COM 명시 + collision + PID gain
- **막힘 11: 시뮬 켜자마자 페어 즉시 움직임** — 트러블슈팅 #10. BE 의 pending task 정리

- **검증 완료 / 미완 정리**

  | 항목 | 상태 |
  |---|---|
  | MQTT broker (EC2 8083) 통합 | ✅ |
  | BE 풀맵 (C=7) 배포 | ✅ |
  | OrderQueue 직렬 처리 | ✅ |
  | BE 경로 산정 (ENTRY/STANDBY/EXIT) | ✅ |
  | QoS TL 매칭 | ✅ |
  | 2 mqtt_client_node + state.agvPosition | ✅ |
  | BE → MQTT → sim 풀 사이클 트리거 | ✅ (BE entry 호출 → sim 페어가 order 수신) |
  | **페어 정상 운동** | ❌ (pure_pursuit + reverse 결함, 팀 결정 대기) |
  | /estop_cmd 시뮬 처리 | ❌ (구독 노드 없음, 컨트롤러 재설계에 묶음) |

### 2026-05-19~20 — Task 7: 시뮬 모델링 정합 + 다수 차량 + 풀스택 통과

- **로봇 URDF 모델 매칭 (사양서 v6.1)**
  - 차체 단순 box → **`+` (십자) 형태** — 2-box cross (가로 0.24×0.14 + 세로 0.14×0.24 겹침). 5 box 분할 방식보다 seam 자연스러움 (트러블슈팅 #26 의 mesh scale 분석과 별개)
  - 하판/벽/상판 3층 sandwich (8mm + 34mm pillar + 8mm)
  - body z 들어올림 (`body_z_offset=0.025`) — 휠이 측면 노출되도록
  - 메카넘 휠 visual: 노란 hub + 검정 롤러 9개 (45° tangent) — 사진 매칭
  - 그리퍼 암: box → 얇은 흰 cylinder (Ø10mm × 80mm)
  - 상판 LiDAR cylinder (Ø50mm)
  - 서보 mount 가시화 — STL mesh 시도 후 box 유지

- **차량 mesh import (Ioniq 5 + EV6/GV70/Model3)**
  - 4 mesh natural unit 모두 달라 scale 개별 계산 — 트러블슈팅 #26 (Python world bbox calc)
  - kinematic_attach 의 차량 z_offset / yaw 정렬 — 차량 장축이 페어 분리축과 평행

- **kinematic_attach 다수 차량 지원** — 트러블슈팅 #27, #32
  - 단일 `car_name` → `car_names` list
  - `/cars/registry` 토픽 (latched JSON) subscribe
  - lift 시 페어 midpoint 와 거리 매칭 (`attach_max_distance=0.5`)
  - **registry merge** (replace X) — entry car 보존

- **car_spawner 노드 신규** — 트러블슈팅 #32, #34
  - `allowed_apriltag_ids` allowlist
  - `ioniq_apriltag_ids` / `tesla_apriltag_ids` 강제 매핑
  - `rotated_apriltag_ids` (P2/P4 행 통로 방향 회전)
  - builder.py 좌표 미러 (BE REST 호출 없이 자체 계산) — 시뮬 startup 빠름

- **막힘 1: glb `package://` URI 미해석** — 트러블슈팅 #25. 상대경로 + `GZ_SIM_RESOURCE_PATH` 로 해결
- **막힘 2: 차량 사이즈 격차 (mesh natural unit 다름)** — 트러블슈팅 #26. node hierarchy transform 적용한 world bbox 로 정확한 scale 계산
- **막힘 3: ROS2 launch 빈 list 파라미터 fail** — 트러블슈팅 #28. `[-1]` placeholder
- **막힘 4: glb metallic-roughness texture 에러** — 트러블슈팅 #29. 무해, 무시
- **막힘 5: kinematic_attach registry 통째 교체 → entry car 사라짐** — 트러블슈팅 #27. merge 로 변경
- **막힘 6: 페어가 슬롯에 남아있는데 새 entry → cte 폭발** — 트러블슈팅 #35. EC2 reset + 시뮬 재시작
- **결과**: 입차/출차 풀사이클 통과 + standby 자동 복귀 + 다수 차량 + 거리 매칭 attach 동작 ✅

### 2026-05-20 — Task 8 (hotfix SM-308): 시연 직전 조정

- **시뮬 측 추가** (`hotfix/SM-S14P31A109-308`):
  - 사전 주차 16 슬롯 차량 spawn (apriltag 1/7/11/12/13/15/22/24/27/28/31/32/34/43/45/48), 모두 Ioniq 5
  - P2 (22/24/27/7), P4 (43/45/48) 행 차량 yaw=−π/2 (통로 방향) — `rotated_apriltag_ids`
  - 시뮬 2배속 시도 — 트러블슈팅 #30 (CPU 한계로 미실효, 원복)
  - robot_state_publisher log level → ERROR (`Moved backwards in time` 워닝 폭주 억제)

- **FE 측 동시 조정**:
  - `EntryZoneCars.tsx` — entry zone 차량 표시 비활성 (시뮬 spawn 차량과 중복)
  - `KioskMapPreview.tsx` — DEMO_ENTRY/EXIT_PATH 재작성, 주차 슬롯 row 통과 X (통로/aisle 만 경유)
  - 입차 경로: `3 → 2 → 5 → 4 → 21 → 20 → 14` (entry → corr → aisle1 → P1-5)
  - `RobotMarker.tsx` — heading ±π unwrap (트러블슈팅 #31)

- **막힘**: 시뮬 2배속 실효화 — `<real_time_factor>2.0</real_time_factor>` + step 0.002 시도 CPU 한계로 RTF 1.0 그대로. 로봇 속도 직접 변경 (vx 0.2→0.4) 은 컨트롤러 발산. **수동 Gazebo GUI 슬라이더 가속** 으로 시연 진행

---

## 시연 PC 빠른 셋업 (Task 6 이후 확정 워크플로)

새 PC 에서:
```bash
# 1. WSL 환경 (Step 1~8) — ROS2 Jazzy + Gazebo Harmonic
# 2. paho-mqtt + gz.transport (Step 9)
sudo apt install -y python3-paho-mqtt python3-gz-transport13 python3-gz-msgs10

# 3. ~/ 에 clone (Step 10)
cd ~ && git clone https://lab.ssafy.com/s14-final/S14P31A109.git
cd S14P31A109 && git checkout feat/SM-S14P31A109-297-시뮬레이터

# 4. 심볼릭 링크 + 빌드 (Step 11)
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

# 5. 시뮬 기동 (Step 13)
ros2 launch apro_sim spawn_pair.launch.py
# 기본 broker = k14a109.p.ssafy.io:8083 (EC2 Lightsail SG 우회 포트)
# 로컬 mosquitto 쓰려면: mqtt_broker:=localhost mqtt_port:=1883
```

EC2 측 (시연 첫 부팅 또는 reseed 필요 시, Step 12):
```bash
ssh -i K14A109T.pem ubuntu@k14a109.p.ssafy.io
cd /var/lib/jenkins/workspace/apro-deploy

# mosquitto 8083 포트 매핑 추가 (Lightsail SG 우회)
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

입차 트리거 (시뮬 켜진 상태에서):
```bash
sudo docker exec apro-backend python -c "
import urllib.request, json
data = json.dumps({'license_plate':'12가3456'}).encode()
req = urllib.request.Request('http://localhost:8000/api/v1/parking/entry', data=data, headers={'Content-Type':'application/json'}, method='POST')
print(urllib.request.urlopen(req).read().decode())
"
```

---

## 운영 인계 / 후속 백로그

| 항목 | 우선순위 | 비고 |
|---|---|---|
| **페어 컨트롤러 재설계 ADR** | **최우선** | pure_pursuit ↔ 페어 그리퍼 메커니즘 충돌 (트러블슈팅 #11). 옵션 A/B/C 중 팀 합의 후 robot/ 측 구현 |
| follower_node CTE 검사 grace period | 중 | 트러블슈팅 #12. path 진입 전엔 CTE skip 또는 BE 가 첫 노드에 현재 위치 포함 |
| `/estop_cmd` 시뮬 처리 | 중 | 컨트롤러 재설계 시 함께 (follower_node 가 /estop_cmd 구독해 cmd_vel 0 발행) |
| Lightsail SG 1883 영구 개방 | 중 | 콘솔 접근 시. override.yml 8083 우회 제거 가능 |
| BE state_handler connection topic 처리 명시 ADR | 낮 | 현재 main.py 가 처리하는데 코드 따로 흩어짐. 모듈 일원화 |
| 시뮬 측 `/lift_cmd` discovery race 안정화 | 낮 | TL QoS 또는 sequencer 패턴 (현재 `--rate` 우회) |
| Gazebo `world` 의 multi-pair 시연 (N>1) | 낮 | README 의 "다중 페어 동시 task 처리" 목표 |

---

## 부록 A. BE 가 보내는 MQTT VDA5050 Order 페이로드 (현재 BE 발행 기준)

**전송 채널:** MQTT topic `uagv/v2/apro/{robot_code}/order` (QoS=1, retain=False)
**Payload:** VDA5050 표준 Order JSON 1개 = task 1개
**한 입차/출차 사이클 = 4 Order 연속 발행** (move/lift/move/lower)

> **참고:** dispatcher 는 4 task 를 ~3ms 안에 burst 발행 (state ack 안 기다림). 로봇 측의 `apro_mqtt_bridge.order_queue.OrderQueue` 가 직렬 처리 + `FollowerStatus.STATE_ARRIVED` 또는 lift 완료 timeout 받으면 다음 task dispatch.

### A-1) move task 예시 (standby → entry)

```json
{
  "headerId": 0,
  "timestamp": "2026-05-19T02:00:20.737Z",
  "version": "2.0.0",
  "manufacturer": "apro",
  "serialNumber": "robot1",

  "orderId": "2859e0f9-6d03-4ee2-9014-f47297d045d3",
  "orderUpdateId": 0,

  "taskId": 11,
  "taskType": "move",
  "destination": "entry",
  "seq": 1,

  "nodes": [
    {"nodeId": "6", "sequenceId": 1, "released": true,
     "nodePosition": {"x": 0.0,    "y": 0.0,   "theta": null, "mapId": "apro_map"},
     "actions": []},
    {"nodeId": "5", "sequenceId": 3, "released": true,
     "nodePosition": {"x": -0.875, "y": 0.0,   "theta": null, "mapId": "apro_map"},
     "actions": []},
    {"nodeId": "2", "sequenceId": 5, "released": true,
     "nodePosition": {"x": -0.875, "y": 0.875, "theta": null, "mapId": "apro_map"},
     "actions": []},
    {"nodeId": "3", "sequenceId": 7, "released": true,
     "nodePosition": {"x": 0.0,    "y": 0.875, "theta": null, "mapId": "apro_map"},
     "actions": []}
  ],

  "edges": [
    {"edgeId": "6_5", "sequenceId": 2, "released": true,
     "startNodeId": "6", "endNodeId": "5", "maxSpeed": null,
     "actions": [
       {"actionId": "uuid-...", "actionType": "setMotionMode",
        "blockingType": "HARD",
        "actionParameters": [{"key": "mode", "value": "reverse"}]}
     ]},
    {"edgeId": "5_2", "sequenceId": 4, "released": true,
     "startNodeId": "5", "endNodeId": "2", "maxSpeed": null, "actions": []},
    {"edgeId": "2_3", "sequenceId": 6, "released": true,
     "startNodeId": "2", "endNodeId": "3", "maxSpeed": null,
     "actions": [
       {"actionId": "uuid-...", "actionType": "setMotionMode",
        "blockingType": "HARD",
        "actionParameters": [{"key": "mode", "value": "forward"}]}
     ]}
  ]
}
```

### A-2) lift / lower task 예시 (이동 없는 task)

```json
{
  "headerId": 1,
  "timestamp": "...",
  "version": "2.0.0",
  "manufacturer": "apro",
  "serialNumber": "robot1",
  "orderId": "uuid-...",
  "orderUpdateId": 0,
  "taskId": 12,
  "taskType": "lift",
  "destination": null,
  "seq": 2,
  "nodes": [
    {"nodeId": "3", "sequenceId": 1, "released": true,
     "nodePosition": {"x": 0.0, "y": 0.875, "theta": null, "mapId": "apro_map"},
     "actions": []}
  ],
  "edges": []
}
```

`taskType="lower"` 도 동일 구조 — `nodes` 1개 (현재 위치), `edges` 비움. 로봇 측 `order_translator` 가 `is_move=False` 로 분기해 `/lift_cmd Bool` 발행.

### A-3) 필드 의미

| 필드 | 의미 | 출처 |
|---|---|---|
| `headerId` | topic 별 단조 증가 | mqtt_client_node 의 hid counter |
| `serialNumber` | 대상 로봇 (`robot1`/`robot2`) | dispatcher 의 robot 선택 (`robot_role='leader'` 인 robot) |
| `orderId` | UUID v4 (task 고유 식별) | dispatcher 생성 |
| `orderUpdateId` | MVP=0 (경로 중간 수정 안 함) | 고정 |
| `taskId` | DB `robot_task.id` | DB |
| `taskType` | `move` / `lift` / `lower` | `path_service.plan_entry_tasks` 또는 `plan_exit_tasks` |
| `destination` | `entry` / `slot` / `exit` (move 만) | task 생성 시점 |
| `seq` | 한 사이클 내 순번 (1~4) | task 순서 |
| `nodes[]` | 경유 apriltag 좌표 (홀수 seq: 1,3,5,…) | `find_path_without_conflict` 결과 |
| `edges[]` | 인접 노드 연결 (짝수 seq: 2,4,6,…) | nodes[i]→nodes[i+1] |
| `edges[].actions` | `setMotionMode` 만 사용 (edge[0] + 회전 직후 edge[k]) | `order_builder.build_edges` |

### A-4) setMotionMode 삽입 규칙 (`order_builder.py:174-185`)

```
edge[0]               → start_motion_mode (기본 "reverse")
edge[first_turn + 1]  → "forward"  (단, start_motion_mode=="reverse" 일 때만)
나머지 edges          → actions: []
```

`start_motion_mode` 는 `path_service.determine_start_motion_mode` 가 결정:
- 직전 done task 들 중 회전 없는 직선 task 개수가 홀수 → "forward"
- 짝수(0 포함) → "reverse"
- 이력 없으면 "reverse" (기본)

> **참고**: VDA5050 spec 상 `nodes[0]` = path 시작, `nodes[-1]` = 도착. `find_path_without_conflict` 가 NetworkX shortest_path 반환이라 항상 `[current_node, ..., destination_node]` 순. BE 직렬화 정방향 보장 (트러블슈팅 #11 디버깅 시 확인 완료).

### A-5) 수동 발행 테스트 (broker 직접)

```bash
# EC2 안 또는 시뮬 PC 에서 (broker reachable 시)
mosquitto_pub -h k14a109.p.ssafy.io -p 8083 \
  -t 'uagv/v2/apro/robot1/order' \
  -m "$(cat <<'EOF'
{
  "headerId": 99,
  "timestamp": "2026-05-19T12:00:00.000Z",
  "version": "2.0.0",
  "manufacturer": "apro",
  "serialNumber": "robot1",
  "orderId": "manual-test-001",
  "orderUpdateId": 0,
  "taskId": 9001,
  "taskType": "move",
  "destination": "entry",
  "seq": 1,
  "nodes": [
    {"nodeId": "6", "sequenceId": 1, "released": true,
     "nodePosition": {"x": 0.0, "y": 0.0, "theta": null, "mapId": "apro_map"},
     "actions": []},
    {"nodeId": "3", "sequenceId": 3, "released": true,
     "nodePosition": {"x": 0.0, "y": 0.875, "theta": null, "mapId": "apro_map"},
     "actions": []}
  ],
  "edges": [
    {"edgeId": "6_3", "sequenceId": 2, "released": true,
     "startNodeId": "6", "endNodeId": "3", "maxSpeed": null, "actions": []}
  ]
}
EOF
)"
```

BE 거치지 않고 sim 만 검증할 때 유용 (트러블슈팅 #11 등 메커니즘 분리 진단).

---

## 부록 B. pure_pursuit + reverse 무한 발산 수학 분석 (트러블슈팅 #11 보강)

페어가 standby (0, 0) yaw=π/2 (북향) 에서 출발하는 케이스에서 **왜 무한 후진/곡선 발산하는지** 수식 추적.

### B-1) 입력 (시뮬 첫 move task, reverse=True)

- 페어 leader pose: `(0, 0.225, yaw=π/2)`, follower `(0, -0.225, yaw=π/2)`
- `pair_center` = `(0, 0)` (= waypoints[0] = standby 노드 id 6)
- path: `[(0,0), (-0.875,0), (-0.875,0.875), (0,0.875)]` (standby → aisle1_r → corr_p1 → entry)
- `reverse_mode = True`, `vx = -target_linear_velocity = -0.2`

### B-2) lookahead 계산 (`pure_pursuit.py:6 find_lookahead_point_on_path`)

```python
# robot 이 segment 0 의 시작점 (t=0) 에 있음
# Ld=0.4 만큼 segment 0 위에서 forward walk
# segment 0 = (0,0) → (-0.875, 0)
# new_t = 0.4 / 0.875 ≈ 0.457
# lookahead = (0, 0) + 0.457 * (-0.875, 0) = (-0.4, 0)
```

→ **lookahead = (-0.4, 0)** (path 의 정방향 0.4m 지점)

### B-3) omega 계산 (`pure_pursuit.py:66 compute_angular_velocity`)

```python
dx = lookahead[0] - robot[0] = -0.4 - 0 = -0.4
dy = lookahead[1] - robot[1] = 0 - 0 = 0
alpha = normalize(atan2(dy, dx) - robot_yaw)
      = atan2(0, -0.4) - π/2
      = π - π/2
      = +π/2    # lookahead 가 robot 의 왼쪽 (북향 기준 서쪽)

omega = 2 * vx * sin(alpha) / Ld
      = 2 * (-0.2) * sin(π/2) / 0.4
      = 2 * (-0.2) * 1 / 0.4
      = -1.0    # 시계방향 (북향 → 동쪽으로 face 회전)
```

### B-4) 결과 운동

- `vx = -0.2` (후진), `omega = -1.0` (시계방향 회전)
- 페어가 북향에서 시계방향 (동쪽) 으로 회전하며 후진
- 페어가 동쪽 + 약간 남쪽으로 이동 (yaw 변화 + 후진의 합성)
- **path (서쪽 방향) 에서 점점 멀어짐**

### B-5) 왜 잘못됐나

forward 모드 (`vx = +0.2`) 였으면:
- `omega = 2 * 0.2 * 1 / 0.4 = +1.0` (반시계, 북향 → 서쪽으로 face 회전)
- forward + 반시계 = 페어가 path 따라 곡선 추종 ✓ 정상

reverse 모드에서:
- `vx` 부호만 반전, `alpha` 와 lookahead 점은 그대로
- omega 부호도 자동 반전 (vx 곱하기 때문)
- 결과: **omega 방향이 정확히 반대로 작동**
- forward 에서 좌회전해야 하는 곳을 reverse 에서는 우회전 → path 에서 발산

### B-6) 표준 fix 패턴 (2가지)

**fix 1: lookahead 를 reverse 시 backward walk**
```python
def find_lookahead_point_on_path(robot_xy, waypoints_xy, Ld, reverse=False):
    if reverse:
        # backward walk: 가장 가까운 segment 의 t 에서 -Ld 만큼 역방향
        ...
```

**fix 2: alpha 보정 (reverse 시 alpha + π)**
```python
alpha = atan2(dy, dx) - robot_yaw
if reverse:
    alpha = normalize(alpha + π)  # vehicle 이 lookahead 의 반대 방향을 봄
omega = 2 * abs(vx) * sin(alpha) / Ld
```

둘 다 robot/ 코드 (apro_waypoint_follower) 수정 필요. **현재 컨트롤러 재설계 ADR 보류 중** 이라 둘 중 하나 채택 또는 3-mode 전환과 함께 처리.

### B-7) 추가: pair 메커니즘 충돌 (더 근본적 결함)

페어 그리퍼 결합 시 두 로봇이 물리적으로 연결됨. 이때 가능한 운동:
- FORWARD: 둘 다 같은 vx, omega=0 → 직진
- REVERSE: 둘 다 vx 음수, omega=0 → 후진
- ROTATE-around-midpoint: leader vy=+r*ω, follower vy=-r*ω, 둘 다 ω 동일 → 두 로봇 중점 기준 공전

**pure_pursuit 곡선** (omega 0 아닌 채 vx 도 있음) 은 두 로봇 회전 반경이 달라 페어를 물리적으로 끊거나 그리퍼 force 폭주. **메커니즘 자체가 pure_pursuit 와 호환 X**.

따라서 fix 1/2 는 reverse 발산만 해결할 뿐 곡선 주행 자체 문제는 그대로. **3-mode 컨트롤러로의 재설계가 근본 해결**.

---

## 시연 전 마지막 체크 (5분)

```bash
# 1. EC2 컨테이너 6개 healthy + mosquitto 8083 매핑
ssh -i K14A109T.pem ubuntu@k14a109.p.ssafy.io 'sudo docker ps | grep -E "mosquitto|backend"'
# 0.0.0.0:8083->1883 매핑 확인

# 2. 시뮬 PC 에서 broker 도달
# (PowerShell)
Test-NetConnection k14a109.p.ssafy.io -Port 8083
# TcpTestSucceeded : True

# 3. 시뮬 launch + MQTT connect 로그 (14초 후)
ros2 launch apro_sim spawn_pair.launch.py
# [robot1.mqtt_client_node] MQTT connected
# [robot2.mqtt_client_node] MQTT connected

# 4. sim state 가 EC2 broker 로 도달
# (EC2 안에서)
mosquitto_sub -h localhost -p 1883 -t 'uagv/v2/apro/robot1/state' -C 1 | \
  python3 -c "import sys, json; d=json.loads(sys.stdin.read()); print('agvPosition:', d.get('agvPosition'))"
# {'x': ..., 'y': ..., 'positionInitialized': True}

# 5. robot1=idle 인지 (BE restart 후 30s 이상 대기 후)
sudo docker exec apro-postgres psql -U apro -d apro -c "SELECT robot_code, status FROM robot;"
# robot1 | idle 확인

# 6. entry 호출 → sim 페어가 order 수신
sudo docker exec apro-backend python -c "
import urllib.request, json
data = json.dumps({'license_plate':'시연0001'}).encode()
req = urllib.request.Request('http://localhost:8000/api/v1/parking/entry', data=data, headers={'Content-Type':'application/json'}, method='POST')
print(urllib.request.urlopen(req).read().decode())
"
# 시뮬 터미널 A 에 [robot1.mqtt_client_node] Order queued ... × 4 로그
```

**알려진 시연 한계 (사전 공지 필요):**
- 페어 실제 운동 = pure_pursuit + reverse 결함으로 비정상. 컨트롤러 재설계 보류 중 (트러블슈팅 #11)
- estop 버튼 누름 → BE/MQTT 까지 전달은 정상이나 sim 페어 정지 안 함 (트러블슈팅 #16)
- 시연 시나리오에서 위 두 항목이 안 보이도록 시각 정지 (cross_track_error_threshold) 활용
