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
