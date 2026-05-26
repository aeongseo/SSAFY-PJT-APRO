// 로봇별 mock 메타데이터.
//
// 실제 BE/DB 에 컬럼이 없는 정보 (배터리/펌웨어 등) 를 시연용으로 임의값 제공.
// 추후 BE 에 컬럼이 추가되면 이 상수를 제거하고 API 응답으로 대체.

interface RobotMockMeta {
  /** 배터리 잔량 % (0~100) */
  battery: number;
  /** 펌웨어 버전 (예시) */
  firmware: string;
}

const MOCK: Record<number, RobotMockMeta> = {
  1: { battery: 78, firmware: 'v1.4.2' },
  2: { battery: 54, firmware: 'v1.4.2' },
};

export function getRobotMock(robotId: number): RobotMockMeta | null {
  return MOCK[robotId] ?? null;
}

/** 배터리 잔량을 색 톤 카테고리로 변환. */
export function batteryTone(percent: number): 'high' | 'mid' | 'low' | 'critical' {
  if (percent >= 60) return 'high';
  if (percent >= 30) return 'mid';
  if (percent >= 15) return 'low';
  return 'critical';
}

/** batteryTone → Tailwind text color class. */
export const BATTERY_TEXT_CLASS: Record<ReturnType<typeof batteryTone>, string> = {
  high: 'text-emerald-400',
  mid: 'text-sky-400',
  low: 'text-amber-400',
  critical: 'text-rose-400',
};

/** batteryTone → Tailwind bg color class (게이지 등). */
export const BATTERY_BG_CLASS: Record<ReturnType<typeof batteryTone>, string> = {
  high: 'bg-emerald-500',
  mid: 'bg-sky-500',
  low: 'bg-amber-500',
  critical: 'bg-rose-500',
};
