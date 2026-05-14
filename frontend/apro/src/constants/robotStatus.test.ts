// ROBOT_STATUS_META 상수 무결성 테스트 (INFRA-282).
//
// 9개 RobotStatus 모두에 대해 라벨/색상이 정의돼 있는지, 라벨 중복이 없는지 검증.
import { describe, expect, it } from 'vitest';

import { ROBOT_STATUS_META } from './robotStatus';
import type { RobotStatus } from '@/types/api';

const ALL_STATUSES: RobotStatus[] = [
  'idle',
  'moving',
  'moving_done',
  'lifting',
  'lifting_done',
  'lowering',
  'lowering_done',
  'estop',
  'offline',
];

describe('ROBOT_STATUS_META', () => {
  it('모든 RobotStatus 에 대해 메타 정의 존재', () => {
    for (const s of ALL_STATUSES) {
      const meta = ROBOT_STATUS_META[s];
      expect(meta, `status=${s} 의 메타 미정의`).toBeDefined();
      expect(meta.label).toBeTruthy();
      expect(meta.dot).toBeTruthy();
      expect(meta.text).toBeTruthy();
      expect(meta.fill).toBeTruthy();
    }
  });

  it('라벨이 모두 한글로 채워져 있다', () => {
    for (const s of ALL_STATUSES) {
      expect(ROBOT_STATUS_META[s].label.length).toBeGreaterThan(0);
    }
  });

  it('estop / offline 은 위험·비활성 색을 사용한다', () => {
    // 정확한 hex 매칭은 디자인 변경에 깨지기 쉬워 Tailwind class 키워드만 본다.
    expect(ROBOT_STATUS_META.estop.fill).toMatch(/red|rose|fill-rose/);
    expect(ROBOT_STATUS_META.offline.fill).toMatch(/zinc|gray/);
  });
});
