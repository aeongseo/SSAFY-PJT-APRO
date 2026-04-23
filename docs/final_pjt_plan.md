# 로봇 기반 스마트 주차 플랫폼 APRO

> **프로젝트명: APRO (A109팀)**
> 두 대의 자율 AGV가 쌍을 이뤄 차량 모형을 앞뒤로 나눠 들어 올려 자동 주차 및 출차하는 시스템.
> 현대위아 주차 로봇을 레퍼런스 모델로 삼아, 핵심 원리(페어 리프팅·LiDAR·VDA5050)는 유지하되 시연 규모에 맞춰 단순화한다.

## 기획 배경

국내 자동차 등록 대수는 2,500만 대를 넘었지만 도심 주차 인프라는 부족하다. 운전자가 빈 자리를 찾느라 수분~십수분을 배회하며, 이 과정에서 접촉사고와 문콕이 빈번히 발생한다. 기존 주차장은 도어 오픈 공간과 보행 통로로 인해 실제 면적 대비 주차 효율이 60~70%에 그친다. 기계식 주차 타워는 설치비 수억 원에 입출차 대기가 길고, 자율주차(ADAS)는 차량 자체에 기능이 탑재되어야 하므로 비대응 차량은 이용 불가하다.

본 프로젝트는 **바닥 주행형 AGV 두 대가 쌍을 이뤄 차량의 앞·뒤 바퀴를 각각 클램핑해 들어올린 뒤 빈 칸으로 자동 이송**하는 방식이다. 차량 자체 기능에 의존하지 않아 모든 차종에 적용 가능하며, 운전자 하차 후 주차하므로 도어 오픈 공간이 불필요하고, 운전자가 차량을 회전시키기 위해 필요했던 '조작 공간(=회전 여유 공간)'을 제거해 공간을 절약한다. 이로써 동일 면적에 30~40% 더 많은 차량을 수용할 수 있다.

## 시스템 개요

본 프로젝트의 시연 시스템은 **3D프린팅 차량 모형과 두 대의 AGV로 구성된 축소 모델**이다. 3D 프린팅 차량 모형은 실제 차량보다는 매우 가볍게 제작할 예정이며, 현대위아 주차 로봇과 동일한 **앞뒤 분담 페어 리프팅** 원리를 적용해 한 로봇이 차량 앞바퀴 쌍을, 다른 로봇이 뒷바퀴 쌍을 담당한다. 두 로봇은 **부팅 시부터 영구 페어(Pair Identity)로 확립**되어 ROS2 크로스-로봇 채널(`/pair/*`, Pair Channel)을 Fast DDS Discovery Server 기반으로 상시 주고받으며, 클램핑·리프팅이 완료되어 `Lifting` 상태가 되면 **Pair Coupled Mode**에 진입해 이 구간에만 `/pair/*`가 제어 주 경로가 된다. 시연 규모(축척)는 부품 수령·조립 단계에서 최종 확정하며, 현대위아 실제 로봇(1,900×1,200×110mm)의 약 **1/4 ~ 1/6** 수준을 목표로 한다.

## 아키텍처

시스템은 3계층(Tier)으로 구성된다. 상세 다이어그램은 `system_architecture.png` 참조.

### Tier 1 — 사용자 인터페이스

- **입차 키오스크**(React): 운전자가 차량번호를 입력하고 주차를 요청. 통신은 HTTPS.
- **관리자 대시보드**(React): 실시간 주차장 맵에 빈 칸·점유·로봇 위치·상태를 WebSocket(WSS)으로 스트리밍. 관리자는 여기서 출차 대상 차량을 선택한다.

### Tier 2 — 관제 서버 (AWS EC2)

- **Nginx + TLS**: 리버스 프록시·정적 파일 서빙. Let's Encrypt.
- **FastAPI 백엔드**: REST(차량 등록·출차 요청)·WebSocket(대시보드 스트림)·`aiomqtt` MQTT 클라이언트. 경로 계산 모듈(무게중심 경로 + 오프셋)을 포함한다.
- **Mosquitto MQTT 브로커**: VDA5050 코어 토픽(`order`·`state`·`connection`)을 MQTTS 8883/ACL로 라우팅.
- **PostgreSQL**: 차량·슬롯 할당·작업 이력·로봇 상태 저장.
- **UFW 방화벽**: 허용 포트 22·80·443·8883.

### Tier 3 — 자율주행 로봇 쌍 (2대)

각 로봇의 치수는 320×260×121mm(상부 데크 20mm는 LiDAR 전용), 구성은 아래와 같다.

- **RPi5(Ubuntu 24.04 Server + ROS2 Jazzy)**: SLAM·`nav2_amcl`·비전·MQTT 클라이언트·페어 동기 노드. 고수준 로직과 네트워크를 담당.
- **NUCLEO-F446RE**: 4륜 PID·서보 PWM·센서 샘플링·on-board 안전 판단. 저수준 실시간 제어.
- **센서/액추에이터**: RPLIDAR C1(상부 데크), RPi Cam CSI 160도 광각(AprilTag 검출), HC-SR04(전면 벽 충돌 감지 전용), MG958 서보 ×2 + 클램프 암 ×4(100mm), TT 엔코더 메카넘 휠 ×4, LED ×4.
- **전원**: 3S 18650(11.1V 20A, 모터/서보 계통) + PD 보조배터리(USB-C 5V 65W, RPi5 전용, 노이즈 격리). 1대당 DC-DC 2종 사용 — **DC-DC #1 5V 로직용, DC-DC #2 6V 서보용** (2대 전체에서 총 4개).

### 통신 계층

3계층 통신 구조를 따른다(ADR-0006·0007).

| 계층 | 매체 | 용도 | 지연 허용 |
|---|---|---|---|
| 키오스크·대시보드 ↔ 서버 | HTTPS + WSS | 사용자 요청·실시간 맵 | 50~200ms |
| 서버 ↔ 로봇 2대 | MQTT(Wi-Fi) + VDA5050 코어 | 작업 할당·개별 경로·상태 보고 | 10~50ms |
| 로봇 ↔ 로봇 (Pair Channel, 상시) | ROS2 크로스-로봇 토픽 (Fast DDS Discovery Server, 동일 Wi-Fi LAN) | 페어 하트비트·e-stop·리프팅 동기·속도/헤딩 맞춤 | < 20ms 목표 |
| 로봇 내부 RPi5 ↔ NUCLEO | CAN 버스 (RS485 CAN HAT + NUCLEO 내장 CAN) | 모터·서보·센서·안전 메시지 | < 5ms |

**경로 할당은 서버가 두 로봇에 개별 전송**하지만, 두 로봇이 모두 `Lifting` 상태에 도달해 **Pair Coupled Mode에 진입**한 순간부터 리프팅 트리거·속도/헤딩 미세 조정·이동 중 e-stop은 `/pair/*` 크로스-토픽이 제어 주 경로가 된다. **안전 1차 방어선은 NUCLEO의 on-board 판단**이며, 페어 간 e-stop 전파는 `/pair/*`가 부팅 시부터 상시 가용하므로 Coupled Mode 여부와 무관하게 상시 유효한 보조 경로다.

> ⚠️ **회로도_신호제어배선.png는 구 버전**으로, RPi5↔NUCLEO 구간이 UART로 그려져 있다. 본 문서 및 ADR-0007이 최신 결정(CAN)이며, 회로도는 추후 갱신 예정.

## MVP 범위

**MVP의 성공 조건은 "한 쌍의 로봇이 차 모형 한 대를 페어 동기화로 들어 지정 지점까지 이동해 안착시키는 end-to-end 흐름"이다.** 이에 포함·제외되는 것은 ADR-0001에 정의되어 있다.

- **포함**: 로봇 2대 및 차 모형 제작, 페어 리프팅 기구·제어, LiDAR 바퀴 정렬, ROS2 페어 통신, 관제 서버 최소 기능(입차·출차 명령·state 수신), 관리자 대시보드 최소 UI.
- **제외(스트레치)**: 다중 페어 MAPF, 경로 이탈 감지 및 재경로 계산(FS-03), 키오스크 셀프 출차, 번호판 OCR, IR 센서 슬롯 점유 자동 감지, 고가용성·장애 복구 자동화, 프로덕션 배포.

## 기능

- **페어 리프팅 자동 주차**: 두 로봇이 차 모형 앞·뒤에서 각각 하부로 진입 → 좌우 클램프 암이 타이어를 감싸 고정 → 들어올림 → 빈 칸까지 공동 이송 → 내려놓기.
- **LiDAR 기반 바퀴 정렬**: 각 로봇이 RPLIDAR C1 포인트 기하 피팅으로 담당 타이어 쌍의 중심 좌표를 추정해 정렬한다(ADR-0003). HC-SR04는 전면 벽 충돌 감지 용도로 한정.
- **AprilTag 중심 위치 인식 (+ 필요 시 LiDAR 보정)**: AprilTag에 매핑된 좌표를 기반으로 이동 로직을 구성하는 것을 1차안으로 한다. AprilTag 단독으로 정밀도가 부족할 경우 LiDAR + `nav2_amcl`을 결합해 보정한다(ADR-0004).
- **페어 동기화 (3층 구조)**: Pair Identity(부팅 시부터 영구 페어 `pair_A = {front, rear}`) · Pair Channel(부팅 시부터 상시 가용 `/pair/*`, Fast DDS Discovery Server 기반) · Pair Coupled Mode(두 로봇 모두 `Lifting` 상태 진입 시 제어 주 경로가 `/pair/*`로 스위칭). 리프팅 "1-2-3 동시 up" 타임스탬프 트리거·e-stop 브로드캐스트·속도/헤딩 미세 조정은 ROS2 크로스-로봇 토픽으로 처리한다(ADR-0006).
- **차량 위치 실시간 추적**: 관리자 대시보드에 주차장 맵을 표시하고 로봇 `state`를 100ms 주기로 스트리밍.

## 동작 흐름

### 입차

```
① 운전자가 키오스크에 차량번호 입력 → DB에 (차량번호, 슬롯ID, 입차시각) 저장

② 서버가 빈 슬롯 배정 및 차량 무게중심 기준 경로 계산
   → 전륜 오프셋·후륜 오프셋 적용해 로봇별 경로 생성
   (이 시점에 입차 공간 → 주차 슬롯 운반 경로가 확정됨.
    리프팅 이후 재계산은 하지 않음)

③ 서버가 두 로봇에 VDA5050 `order` 동시 발행
   (역할 명시: "로봇1=전륜, 로봇2=후륜")

④ 두 로봇이 동일 시각 T에 출발, 차량 모형까지 자율 주행
   (이 구간까지는 서버가 로봇별로 개별 경로를 지시)

⑤ 각 로봇이 담당 타이어 쌍에 정렬
   (LiDAR 포인트 기하 피팅으로 타이어 중심 추정)

⑥ ★ 두 로봇 모두 Lifting 상태 → Pair Coupled Mode 진입 ★
   페어 리프팅: 리더(전륜 로봇)가 ROS2 `/pair/trigger_lift`로
   예약 시각 브로드캐스트 → 두 로봇 동시 서보 상승 → Lifting 완료
   → 리더가 `/pair/coupled_enter` 브로드캐스트

⑦ 페어 주행으로 빈 칸까지 이송
   (ROS2 `/pair/status_*` 교환, 속도·헤딩 미세 조정.
    이 구간은 `/pair/*`가 제어 주 경로)

⑧ 칸 내 정렬 → 동시 클램프 해제 → 차량 안착
   (두 로봇 Lifting=false → Pair Coupled Mode 해제,
    리더가 `/pair/coupled_exit` 브로드캐스트)

⑨ 관제에 `state` 보고 → 대기 위치로 각자 복귀
```

### 출차

```
① 관리자가 대시보드에서 차량(또는 슬롯) 선택

② 서버가 해당 슬롯 좌표로 페어 경로 재계산 → `order` 발행

③ 두 로봇이 해당 슬롯으로 이동 → 담당 바퀴에 정렬 → 페어 리프팅

④ 출구 근처 지정 구역까지 공동 이송 → 안착 → 대기 위치 복귀
```

출차 UX는 관리자 대시보드 전용이며, 키오스크 셀프 출차 및 번호판 OCR은 MVP에서 제외한다(ADR-0009).

## 기술 결정 요약

주요 설계 결정은 `docs/adr/` 아래에 ADR로 박제되어 있다. 본 문서의 내용이 ADR과 충돌할 경우 **ADR이 우선**이며, 본 문서는 개요·요약 성격이다. 아래는 각 ADR의 핵심만 한두 줄로 요약한 것이며, 배경·대안·결과는 링크된 ADR을 참조한다.

### [ADR-0001 MVP 범위](./adr/0001-mvp-scope.md)

**결정**: MVP는 "페어 로봇이 차 모형 한 대를 입차부터 출차까지 end-to-end로 이송 성공"으로 정의한다. 다중 페어 MAPF, 키오스크 셀프 출차, 번호판 OCR, IR 슬롯 센서, HA·프로덕션 배포는 제외(스트레치).

### [ADR-0002 페어 리프팅 — 앞뒤 분담](./adr/0002-pair-lifting-front-rear-split.md)

**결정**: 두 로봇은 동일 기체지만 역할은 "전륜 담당"과 "후륜 담당"으로 분담한다. 역할은 서버가 작업 할당 시 명시적으로 지정한다. 차량 모형 기준: 휠베이스 560~620mm, 지상고 135~150mm.

### [ADR-0003 바퀴 인식은 LiDAR 기반](./adr/0003-wheel-detection-lidar.md)

**결정**: 로봇이 차량 하부에 진입해 타이어 중심을 정렬할 때 **RPLIDAR C1 포인트클라우드의 기하 피팅**으로 인식한다. HC-SR04는 전면 벽 충돌 감지 용도로만 한정(초음파 기반 좌우 정렬 금지).

### [ADR-0004 위치 인식 — AprilTag 우선, LiDAR 보정](./adr/0004-localization-apriltag-amcl-hybrid.md)

**결정**: 1차안으로 **AprilTag에 매핑된 좌표**(`apriltag_ros` + RPi Cam)를 기반으로 이동 로직을 구성한다. 이 방식 단독으로 정밀도가 부족할 경우, **LiDAR + `nav2_amcl`을 보정용**으로 결합한다(휠 엔코더 단순 오도메트리로 태그 사이 연속 추적; IMU·EKF 미사용, AprilTag 고밀도 배치로 슬립 감쇄). QR은 범용 카메라와 조합 시 검출 안정성이 떨어져 배제.

### [ADR-0005 경로 계산은 서버 직접](./adr/0005-path-planning-server-direct.md)

**결정**: 경로 계획은 서버가 **차량 무게중심 기준으로 계산**하고 전륜/후륜 오프셋을 적용해 각 로봇에 `order`로 발행한다. **Nav2 planner/BT/controller는 쓰지 않고** `nav2_amcl`만 부분 활용. 이유: 두 로봇이 강체(차량)로 연결된 상태의 제약을 각 로봇 독립 planner로 표현하기 어렵기 때문.

### [ADR-0006 쌍 동기화 — Pair Identity / Channel / Coupled Mode 3층 분리](./adr/0006-pair-sync-ros2-cross-topic.md)

**결정**: Pair를 세 층으로 분리한다. **Pair Identity**(부팅 시부터 영구 `pair_A = {front, rear}`, 서버·로봇 양쪽에 정적 설정)와 **Pair Channel**(부팅 시부터 상시 가용 `/pair/*`, Fast DDS Discovery Server 유니캐스트 — Jazzy 기본 Cyclone DDS 대신 `rmw_fastrtps_cpp` 사용)은 상시 활성. 최상위 **Pair Coupled Mode**만 두 로봇이 모두 `Lifting` 상태일 때 진입하는 전이 상태이며, 이 구간에만 `/pair/*`가 제어 주 경로가 된다. 상위(서버↔로봇)는 MQTT/VDA5050 코어 3토픽을 로봇 개체 기준으로 유지(페어는 서버 내부 엔티티로만 존재). e-stop은 Coupled Mode 여부와 무관하게 상시 유효. 안전 1차 방어선은 각 로봇 NUCLEO의 on-board 판단.

### [ADR-0007 로봇 내부 통신은 CAN](./adr/0007-internal-comm-can.md)

**결정**: 로봇 내부 **RPi5↔NUCLEO는 CAN 버스 500 kbps**(기 보유 RS485 CAN HAT + NUCLEO 내장 CAN 사용). UART 대비 노이즈 내성과 우선순위 처리에서 우위. CAN ID는 `0x00X`(안전·최고 우선순위), `0x1XX`(모터), `0x2XX`(서보), `0x3XX`(센서), `0x4XX`(텔레메트리)로 영역 분할.

### [ADR-0008 VDA5050 코어 준수](./adr/0008-vda5050-core-compliance.md)

**결정**: VDA5050의 **코어 3토픽만 스펙에 맞게 구현** — `order`(서버→로봇 경로 DAG), `state`(로봇→서버 100ms 주기), `connection`(MQTT LWT). `instantActions`·`factsheet`·`visualization`은 MVP 제외. 토픽: `uagv/v2/apro/<robotId>/<topic>`.

### [ADR-0009 출차 UX — 관제 전용](./adr/0009-retrieval-ux-admin-only.md)

**결정**: 출차는 **관리자 대시보드 조작만**으로 수행한다. 키오스크 셀프 출차·모바일 호출·번호판 OCR은 MVP에서 모두 제외. 슬롯↔차량번호 매핑은 입차 시 DB에 저장되므로 OCR 재확인 불필요.

## 레퍼런스 모델

본 프로젝트는 **현대위아(Hyundai WIA)의 주차 로봇 시스템**을 레퍼런스로 한다. (2023년 로보월드 공개, 2026 CES에서 H-Motion 브랜드로 차세대 모델 공개.) 해당 시스템에 대한 상세 분석은 `docs/Reference_현대위아_주차_로봇_시스템_기술_조사_보고서.pdf` 참조. 본 프로젝트(프로젝트명 **APRO**)의 로봇은 현대위아 시스템의 **페어 리프팅 원리·LiDAR 기반 바퀴 인식·VDA5050 통신 구조**를 축소해 차용하며, 실제 차량이 아닌 3D프린팅 차량 모형을 대상으로 시연한다. 축척은 1/4 ~ 1/6 사이에서 부품 수령·조립 단계에 확정한다.

## 현재 보유한 주차 로봇 부품

(필요 시 추가 구매 가능)

| 교보재명 | 구매처명 | 구매URL | 원화 | 수량 | 가격 | 신청이유 |
| --- | --- | --- | --- | --- | --- | --- |
| [STMicroelectronics ] NUCLEO-F446RE | DeviceMart | https://www.devicemart.co.kr/goods/view?no=1376886 | 39,600 | 2 | 79,200 | 로봇 제어를 위한 마이크로 컨트롤러 |
| 개발 보드 [Raspberry Pi 5(8GB)] | SSAFY |  | 173,250 | 2 | 346,500 | 로봇 CPU |
| [DFROBOT] 엔코더 TT 모터(6V 160RPM 120:1) [FIT0450] | DeviceMart | https://www.devicemart.co.kr/goods/view?no=1312228 | 11,140 | 8 | 89,120 | 로봇 구동을 위한 엔코더 모더 |
| [KEYES] 테스트[CH254] 소켓 점퍼 케이블 40P (칼라) (M/F) 20cm | DeviceMart | https://www.devicemart.co.kr/goods/view?no=1321195 | 935 | 1 | 935 | 20cm 암/수 점퍼케이블 |
| [KEYES] 테스트[CH254] 소켓 점퍼 케이블 40P (칼라) (M/M) 20cm | DeviceMart | https://www.devicemart.co.kr/goods/view?no=1321196 | 935 | 1 | 935 | 20cm 수/수 점퍼케이블 |
| [KEYES] 테스트[CH254] 소켓 점퍼 케이블 40P (칼라) (F/F) 20cm | DeviceMart | https://www.devicemart.co.kr/goods/view?no=1321192 | 935 | 1 | 935 | 20cm 암/암 점퍼케이블 |
| [KEYES] 테스트[CH254]소켓 점퍼 케이블 40P (칼라) (M/M) 10cm | DeviceMart | https://www.devicemart.co.kr/goods/view?no=1328409 | 880 | 1 | 880 | 10cm 암/수 점퍼케이블 |
| [KEYES] 테스트[CH254]소켓 점퍼 케이블 40P (칼라) (F/F) 10cm | DeviceMart | https://www.devicemart.co.kr/goods/view?no=1328410 | 770 | 1 | 770 | 10cm 수/수 점퍼케이블 |
| [KEYES] 테스트[CH254]소켓 점퍼 케이블 40P (칼라) (M/F) 10cm | DeviceMart | https://www.devicemart.co.kr/goods/view?no=1328408 | 770 | 1 | 770 | 10cm 암/암 점퍼케이블 |
| 모듈 [Raspberry Pi Camera(160도 광각 카메라 모듈 5MP YR-019)] | SSAFY |  | 34,200 | 4 | 136,800 | 바퀴 인식용 카메라 |
| [OEM] 초음파 거리센서 모듈 HC-SR04 [SZH-EK004] | DeviceMart | https://www.devicemart.co.kr/goods/view?no=1076851 | 1,210 | 2 | 2,420 | 거리 측정용 |
| [SMG-A] 5V 고정 출력 강하형 DC-DC 3A 컨버터 [SZH-PWSD-016] | DeviceMart | https://www.devicemart.co.kr/goods/view?no=1321161 | 3,850 | 2 | 7,700 | 전압 컨버터 |
| [DFROBOT] 메카넘 휠 (80mm) - 우측 [FIT0654] | DeviceMart | https://www.devicemart.co.kr/goods/view?no=12533290 | 8,690 | 4 | 34,760 | 80mm 메카닉 휠(우측) |
| [DFROBOT] 메카넘 휠 (80mm) - 좌측 [FIT0653] | DeviceMart | https://www.devicemart.co.kr/goods/view?no=12533289 | 8,690 | 4 | 34,760 | 80mm 메카닉 휠(좌측) |
| 모듈[LiDAR 거리측정 센서 12M(IP54)] | SSAFY |  | 99,000 | 2 | 198,000 | LiDAR를 통한 장애물 인식 및 거리 측정 |
| 라즈베리파이5 FPC 카메라 케이블 30CM 15P(1.0) TO 22P(0.5) [RBP-AC-009] | 네이버스마트스토어 | https://smartstore.naver.com/smartfocus/products/9908658986?nl-query=%EB%9D%BC%EC%A6%88%EB%B2%A0%EB%A6%AC%ED%8C%8C%EC%9D%B45+FPC+%EC%B9%B4%EB%A9%94%EB%9D%BC+%EC%BC%80%EC%9D%B4%EB%B8%94+30CM+15P%281.0%29+TO+22P%280.5%29&nl-ts-pid=jPsyJsqos5zSmYrcq74-282781&NaPm=ct%3Dmo0rmpa0%7Cci%3D954ee4c0fb01481c251e771e98c2d8aebd4d2c34%7Ctr%3Dsls%7Csn%3D9579454%7Chk%3D3dcbc229e705fc6b3db568a76373c5c5f4320b8f#REVIEW | 3,000 | 2 | 6,000 | 교보재로 받은 카메라 모듈이 파이4전용이므로 파이5로 컨버트해줄 케이블 필요 |
| TowerPro MG958 ServoMotor 서보모터 (ICF1657) | 네이버스마트스토어 | https://smartstore.naver.com/icfactory/products/2728388426?nl-query=MG958+%EC%84%9C%EB%B3%B4%EB%AA%A8%ED%84%B0&nl-ts-pid=jPs1CsqX5mjmQYU5iDC-040491&NaPm=ct%3Dmo0s13so%7Cci%3D88fe0e4b7f0eea119a58e5ed71d2211d942af087%7Ctr%3Dsls%7Csn%3D332443%7Chk%3D3bd3e78e9054f83f9d3a20cfd5093e92f0d1e433 | 17,600 | 4 | 73,400 | 로봇 암 구동용 |
| 모터 드라이브 TB6612FNG 모듈 | 네이버스마트스토어 | https://smartstore.naver.com/smlf20/products/13257691760?NaPm=ct%3Dmo0tlqdk%7Cci%3Da2235165ed2302bacdaea6b455c3fbd48e0a57b3%7Ctr%3Dslsl%7Csn%3D11595494%7Chk%3Dcd219ba44e778fb77be4594025df2c0fa8508600&nl-au=f2708ef1ede946e7a0ad52af32c64bc2&nl-query=%EB%AA%A8%ED%84%B0+%EB%93%9C%EB%9D%BC%EC%9D%B4%EB%B8%8C+TB6612FNG+%EB%AA%A8%EB%93%88 | 8,700 | 4 | 34,800 | 모터 드라이버 |
| 브레드 보드 소형 빵판 400홀 / BREAD B/D 400HOLE | 네이버스마트스토어 | https://smartstore.naver.com/hanchang_mall/products/5816549907?nl-query=%EB%B8%8C%EB%A0%88%EB%93%9C+%EB%B3%B4%EB%93%9C+%EC%86%8C%ED%98%95+%EB%B9%B5%ED%8C%90+400%ED%99%80+%2F+BREAD+B%2FD+400HOLE&nl-ts-pid=jPtn4lqX5mk1b%2FU4M%2Fl-083433&NaPm=ct%3Dmo0vx8js%7Cci%3D035ecb0389c0c9d79e4949cee34e35cb30cea2f4%7Ctr%3Dsls%7Csn%3D314626%7Chk%3D8f58d6bd5247e57117d89db4f6570c76dfa7e240 | 2,500 | 2 | 5,000 | 공용 선이 많아 필요 |
| [ZM] KC인증 18650 리튬배터리 3.7V 2200mAh [ZM18650-2200-KC01] | 디바이스마트 | https://www.devicemart.co.kr/goods/view?no=14117576 | 3,200 | 6 | 19,200 | 배터리 필요 |
| 라즈베리파이 RS485 CAN HAT 장거리 통신 확장 보드 | 네이버스마트스토어 | https://smartstore.naver.com/eleparts/products/5611463579?nl-query=rs485+can+hat&nl-ts-pid=jPtLCwqXKZwssPK085s-438150 | 21,520 | 2 | 43,040 | 로봇 내부 RPi5↔NUCLEO CAN 통신용 (ADR-0007) |
| Coms 배터리 홀더18650 3구 2선 전원 15cm | 네이버스마트스토어 | https://smartstore.naver.com/didgtalfind/products/8329582731?NaPm=ct%3Dmo0vikrs%7Cci%3D412c201b1a906b3c2457bb32c047f19fa67095eb%7Ctr%3Dslsl%7Csn%3D7905514%7Chk%3Df73278cadbd2792e5ecfaf98b6b5a35a1e44f9e5&nl-au=e92de54ac57941a5bacc7a3557cab995&nl-query=%EB%B0%B0%ED%84%B0%EB%A6%AC+%ED%99%80%EB%8D%94%2818650%29+3%EA%B5%AC | 4,060 | 2 | 8,120 | 배터리 모음집 |
| 미니브레드보드R | 네이버스마트스토어 | https://smartstore.naver.com/sciencetree/products/2226263541?NaPm=ct%3Dmo0uyh08%7Cci%3Dbd30f12c6d7e6900ff09a24d9e97e586bbdeec0d%7Ctr%3Dslsl%7Csn%3D268216%7Chk%3D24592f468c434a984fab089496449390aaf360c5&nl-au=ff44a0ba3b4345e2aa6502163f26140b&nl-query=%EB%B8%8C%EB%A0%88%EB%93%9C+%EB%B3%B4%EB%93%9C | 2,100 | 2 | 4,200 | 공용 선이 많아 필요 |
| 크오민 레이저레벨기 부속품 18650 배터리 4구 건전지 충전기 | 네이버스마트스토어 | https://smartstore.naver.com/komar/products/11179301477?NaPm=ct%3Dmo0vuyrc%7Cci%3D04d4f43db40fe8554c2edae4038c59ac209db4d3%7Ctr%3Dslsl%7Csn%3D8217917%7Chk%3Dcc5c64bcd6e4edca3c31a84920a4eaafd30d857e&nl-au=ce1aa074894c485e84251cbf9e0fdb3e&nl-query=18650+%EB%A6%AC%ED%8A%AC%EB%B0%B0%ED%84%B0%EB%A6%AC+%EC%B6%A9%EC%A0%84%EA%B8%B0 | 15,000 | 1 | 15,000 | 배터리충전기 |
| [SMG-A] 5V 고정 출력 강하형 DC-DC 3A 컨버터 [SZH-PWSD-016] | 디바이스마트 | https://www.devicemart.co.kr/goods/view?no=1321161 | 4,850 | 2 | 9,700 | 전압변경 |

## 기대효과

- **주차 용량 증가**: 도어 오픈 공간·보행 통로 불필요 → 기존 대비 동일 면적에 30~40% 더 많은 차량 수용.
- **사고 방지**: 운전자의 주차 조작이 없으므로 접촉사고·문콕·기둥 충돌 원천 차단.
- **운전자 편의성 향상**: 입구에서 차를 맡기고 바로 이동. 주차 시간 0분. 출차도 요청 즉시 자동.
- **공간 활용 최적화**: 배치 알고리즘으로 빈 공간 없이 효율적 배치, 출차 빈도 높은 차량은 출구 근처 배정.
