// 시연(C=1) 백엔드 응답에 추가할 풀맵(C=7) 목 데이터.
//
// 백엔드는 시연 모드에서 9개 노드(id 1~9, 우측 3×3)만 반환한다.
// 프론트 관제 페이지는 풀맵 시각으로 보여주므로, 나머지 42개 노드(id 10~51)와
// 그에 해당하는 26개 슬롯을 클라이언트 측 목 데이터로 보강한다.
//
// 좌표/ID 체계는 backend/apro/graph/builder.py 의 build_node_specs(7) 와 일치.
// 백엔드 코드 변경 시 이 파일도 함께 갱신해야 한다.
import type { AprilTagItem, SlotItem } from '@/types/api';

// ── m 단위 간격 (builder.py 와 동일) ─────────────────────────────────────────
const SLOT_COL_GAP_M = 0.5;
const SLOT_CX_GAP_M  = 0.7;
const CX_ZX_GAP_M    = 0.875;
const P_AISLE_GAP_M  = 0.875;
const P2_P3_GAP_M    = 0.85;

const FULL_COLS = 7;

// x 좌표 — slot col 0~6, cx, zx
const X_CX = -CX_ZX_GAP_M;
const X_SLOT: number[] = Array.from({ length: FULL_COLS }, (_, i) =>
  -(FULL_COLS - 1 - i) * SLOT_COL_GAP_M - SLOT_CX_GAP_M - CX_ZX_GAP_M,
);

// y 좌표 — 행별
const Y_P1     = P_AISLE_GAP_M;
const Y_AISLE1 = 0;
const Y_P2     = -P_AISLE_GAP_M;
const Y_P3     = Y_P2 - P2_P3_GAP_M;
const Y_AISLE2 = Y_P3 - P_AISLE_GAP_M;
const Y_P4     = Y_AISLE2 - P_AISLE_GAP_M;

// ── ID 매핑 (builder.full_node_ids(7) 와 동일) ──────────────────────────────
// 예약 ID 1~9 (백엔드가 시연 모드에서 반환):
//   1=slot1(P1 col6), 2=corr_p1, 3=entry, 4=aisle1[6], 5=aisle1_r,
//   6=standby, 7=slot2(P2 col6), 8=corr_p2, 9=exit
//
// 목으로 추가할 ID 10~51:
//   10~15: P1 col 0~5
//   16~21: Aisle1 col 0~5
//   22~27: P2 col 0~5
//   28~34: P3 col 0~6
//   35~41: Aisle2 col 0~6
//   42~48: P4 col 0~6
//   49: aisle2_r (cx, Aisle2)
//   50: corr_p3  (cx, P3)
//   51: corr_p4  (cx, P4)

function buildMockApriltags(): AprilTagItem[] {
  const tags: AprilTagItem[] = [];

  // P1 col 0~5 (id 10~15) — col 6 (id 1) 은 백엔드
  for (let i = 0; i < FULL_COLS - 1; i++) {
    tags.push({ id: 10 + i, pos_x: X_SLOT[i], pos_y: Y_P1, zone: 'slot' });
  }
  // Aisle1 col 0~5 (id 16~21)
  for (let i = 0; i < FULL_COLS - 1; i++) {
    tags.push({ id: 16 + i, pos_x: X_SLOT[i], pos_y: Y_AISLE1, zone: null });
  }
  // P2 col 0~5 (id 22~27)
  for (let i = 0; i < FULL_COLS - 1; i++) {
    tags.push({ id: 22 + i, pos_x: X_SLOT[i], pos_y: Y_P2, zone: 'slot' });
  }
  // P3 col 0~6 (id 28~34) — 전체 행 목
  for (let i = 0; i < FULL_COLS; i++) {
    tags.push({ id: 28 + i, pos_x: X_SLOT[i], pos_y: Y_P3, zone: 'slot' });
  }
  // Aisle2 col 0~6 (id 35~41)
  for (let i = 0; i < FULL_COLS; i++) {
    tags.push({ id: 35 + i, pos_x: X_SLOT[i], pos_y: Y_AISLE2, zone: null });
  }
  // P4 col 0~6 (id 42~48)
  for (let i = 0; i < FULL_COLS; i++) {
    tags.push({ id: 42 + i, pos_x: X_SLOT[i], pos_y: Y_P4, zone: 'slot' });
  }
  // cx 컬럼 P3/Aisle2/P4 (id 49~51)
  tags.push({ id: 49, pos_x: X_CX, pos_y: Y_AISLE2, zone: null });
  tags.push({ id: 50, pos_x: X_CX, pos_y: Y_P3,     zone: null });
  tags.push({ id: 51, pos_x: X_CX, pos_y: Y_P4,     zone: null });

  return tags;
}

function buildMockSlots(): SlotItem[] {
  const slots: SlotItem[] = [];
  // 목 slot_id 는 음수 — 실제 DB 와 충돌 방지 + UI 에서 클릭 시 detail fetch 막는 마커.
  let mockId = -1;

  // P1-1 ~ P1-6 → apriltag id 10~15
  for (let i = 0; i < FULL_COLS - 1; i++) {
    slots.push({
      slot_id: mockId--,
      slot_code: `P1-${i + 1}`,
      apriltag_id: 10 + i,
      status: 'available',
    });
  }
  // P2-1 ~ P2-6 → apriltag id 22~27
  for (let i = 0; i < FULL_COLS - 1; i++) {
    slots.push({
      slot_id: mockId--,
      slot_code: `P2-${i + 1}`,
      apriltag_id: 22 + i,
      status: 'available',
    });
  }
  // P3-1 ~ P3-7 → apriltag id 28~34 (전체 목)
  for (let i = 0; i < FULL_COLS; i++) {
    slots.push({
      slot_id: mockId--,
      slot_code: `P3-${i + 1}`,
      apriltag_id: 28 + i,
      status: 'available',
    });
  }
  // P4-1 ~ P4-7 → apriltag id 42~48
  for (let i = 0; i < FULL_COLS; i++) {
    slots.push({
      slot_id: mockId--,
      slot_code: `P4-${i + 1}`,
      apriltag_id: 42 + i,
      status: 'available',
    });
  }
  return slots;
}

export const FULLMAP_MOCK_APRILTAGS: AprilTagItem[] = buildMockApriltags();
export const FULLMAP_MOCK_SLOTS: SlotItem[] = buildMockSlots();

/** slot_id 가 음수면 클라이언트 목 데이터 — 백엔드 detail fetch 등에서 제외. */
export function isMockSlotId(slotId: number): boolean {
  return slotId < 0;
}
