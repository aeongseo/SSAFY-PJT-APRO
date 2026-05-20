// 백엔드 응답 타입 정의.
// 백엔드 schemas/* 의 Pydantic 모델과 1:1 대응한다.
// ERD 변경 시 백엔드와 함께 업데이트 필요.

// ── Enum ─────────────────────────────────────────────────────────────────────

export type SlotStatus = 'available' | 'occupied' | 'reserved';

export type ParkingStatus =
  | 'unassigned'
  | 'assigned'
  | 'parked'
  | 'retrieve_requested'
  | 'retrieved';

export type EntryStatus = 'confirmed' | 'rejected';

export type TaskType = 'move' | 'lift' | 'lower';

export type TaskStatus = 'pending' | 'in_progress' | 'done' | 'cancelled';

export type AprilTagZone = 'entry' | 'slot' | 'exit' | 'standby';

export type RobotStatus =
  | 'idle'
  | 'moving'
  | 'moving_done'
  | 'lifting'
  | 'lifting_done'
  | 'lowering'
  | 'lowering_done'
  | 'estop'
  | 'offline';

// ── 입출차 ────────────────────────────────────────────────────────────────────

export interface ParkingEntryRequest {
  license_plate: string;
}

export interface ParkingEntryResponse {
  id: number;
  license_plate: string;
  entry_status: EntryStatus;
  parking_status: ParkingStatus;
  slot_code: string | null;
  entry_time: string | null;
  slot_id: number | null;
}

export interface ParkingExitRequest {
  license_plate: string;
}

export interface ParkingExitResponse {
  record_id: number;
  license_plate: string;
  parking_status: ParkingStatus;
  message: string;
}

// ── 주차 기록 ─────────────────────────────────────────────────────────────────

export interface RecordListItem {
  record_id: number;
  license_plate: string;
  slot_code: string | null;
  parking_status: ParkingStatus;
}

export interface RecordListResponse {
  total: number;
  items: RecordListItem[];
}

// GET /tasks 리스트용 — RecordTaskItem 과 달리 시각/destination 미포함, record_id 포함.
export interface TaskListItem {
  task_id: number;
  robot_id: number;
  record_id: number | null;
  task_type: TaskType;
  seq: number;
  /** BE 가 현재 항상 0 으로 반환 (priority 컬럼 미구현). */
  priority: number;
  status: TaskStatus;
}

export interface TaskListResponse {
  items: TaskListItem[];
}

export interface RecordTaskItem {
  task_id: number;
  robot_id: number;
  task_type: TaskType;
  /** entry | slot | exit | standby (move 가 아닐 때 null). */
  destination: string | null;
  seq: number;
  status: TaskStatus;
  /** 미시작 시 null (ISO 8601). */
  started_at: string | null;
  /** 미완료 시 null (ISO 8601). */
  completed_at: string | null;
}

export interface RecordDetailResponse {
  id: number;
  license_plate: string;
  slot_id: number | null;
  slot_code: string | null;
  entry_time: string | null;
  exit_time: string | null;
  entry_status: EntryStatus | null;
  parking_status: ParkingStatus;
  tasks: RecordTaskItem[];
}

// ── 슬롯 ──────────────────────────────────────────────────────────────────────

export interface SlotItem {
  slot_id: number;
  slot_code: string;
  apriltag_id: number | null;
  status: SlotStatus;
}

export interface SlotListResponse {
  total_slots: number;
  total_available: number;
  items: SlotItem[];
}

export interface SlotRecordInfo {
  record_id: number;
  license_plate: string;
  entry_time: string | null;
  parking_status: ParkingStatus;
  duration_minutes: number;
}

export interface SlotDetailResponse {
  slot_id: number;
  slot_code: string;
  apriltag_id: number | null;
  status: SlotStatus;
  record: SlotRecordInfo | null;
}

// ── 위치 ──────────────────────────────────────────────────────────────────────

export interface LocationLatestResponse {
  pos_x: number;
  pos_y: number;
  heading: number;
  time: string;
}

export interface LocationHistoryItem {
  time: string;
  pos_x: number;
  pos_y: number;
  heading: number;
}

export interface LocationHistoryResponse {
  robot_id: number;
  items: LocationHistoryItem[];
}

// ── 로봇 (예영 BE 명세 기반) ──────────────────────────────────────────────────

export interface RobotListItem {
  robot_id: number;
  robot_code: string;
  status: RobotStatus;
  /** 페어 파트너 로봇의 id (자기참조 FK, UNIQUE). 페어 미설정 시 null. */
  pair_robot_id: number | null;
}

export interface RobotListResponse {
  items: RobotListItem[];
}

export interface RobotDetailResponse {
  robot_id: number;
  robot_code: string;
  status: RobotStatus;
  current_task: Record<string, unknown> | null;
  last_location: {
    pos_x: number;
    pos_y: number;
    heading: number;
    time: string;
  } | null;
  /** 페어 파트너 로봇의 id. 페어 미설정 시 null. */
  pair_robot_id: number | null;
  /** 페어 파트너 로봇의 robot_code. 페어 미설정 시 null. */
  pair_robot_code: string | null;
}

// ── E-stop / Resume (BE 250 머지본 기반) ─────────────────────────────────────

export interface EstopRequest {
  /** 정지 사유. 명세상 "manual_stop" 만 허용. 생략 시 BE 가 manual_stop 으로 처리. */
  reason?: 'manual_stop';
}

export interface EstopResponse {
  robot_id: number;
  status: 'estop';
}

export interface ResumeResponse {
  robot_id: number;
  status: 'idle';
}

// ── 로봇 상태 이력 (예영 BE 165 명세 기반 — Contract-first 가정) ──────────────
// GET /robots/{robot_id}/history?from&to&limit 응답 형태로 가정한다.
// 실제 명세가 다르면 머지 후 보정.

export interface RobotHistoryItem {
  time: string;
  status: RobotStatus;
  task_id: number | null;
}

export interface RobotHistoryResponse {
  robot_id: number;
  items: RobotHistoryItem[];
}

// ── 긴급 로그 (예영 BE 명세 기반) ─────────────────────────────────────────────

export type EmergencyReason =
  | 'sensor_error'
  | 'pair_disconnected'
  | 'alignment_failed'
  | 'apriltag_timeout'
  | 'path_deviation'
  | 'manual_stop';

export interface EmergencyLogItem {
  id: number;
  robot_id: number;
  reason: EmergencyReason;
  task_id: number | null;
  /** VDA5050 errorDescription. BE 가 비워두는 경우 null. */
  description: string | null;
  occurred_at: string;
  resolved_at: string | null;
}

export interface EmergencyLogListResponse {
  items: EmergencyLogItem[];
}

/** PATCH /api/v1/emergency-logs/{log_id}/resolved 응답 (INFRA-294). */
export interface EmergencyResolveResponse {
  id: number;
  resolved_at: string;
}

// ── 태스크 (예영 BE 명세 기반, 본인 구현 영역 X) ─────────────────────────────

export interface TaskPathPoint {
  pos_x: number;
  pos_y: number;
}

export interface TaskDetailResponse {
  task_id: number;
  robot_id: number;
  task_type: TaskType;
  status: TaskStatus;
  destination: 'entry' | 'slot' | 'exit' | 'standby' | null;
  path: TaskPathPoint[] | null;
  started_at: string | null;
  completed_at: string | null;
}

/** PATCH /api/v1/tasks/{task_id}/cancel 응답 (INFRA-294). */
export interface TaskCancelResponse {
  task_id: number;
  status: 'cancelled';
}

// ── AprilTag ──────────────────────────────────────────────────────────────────

export interface AprilTagItem {
  id: number;
  pos_x: number;
  pos_y: number;
  zone: AprilTagZone | null;
}

export interface AprilTagListResponse {
  items: AprilTagItem[];
}

// ── WebSocket 메시지 ──────────────────────────────────────────────────────────

export interface WsLocationMessage {
  robot_id: number;
  pos_x: number;
  pos_y: number;
  heading: number;
  time: string;
}

export interface WsRobotStatusMessage {
  robot_id: number;
  status: RobotStatus;
  task_id: number | null;
}

export interface WsSlotStatusChangedMessage {
  event: 'slot_status_changed';
  slot_id: number;
  slot_code: string;
  status: SlotStatus;
  record_id: number | null;
}

export type WsParkingStatusMessage = WsSlotStatusChangedMessage;
