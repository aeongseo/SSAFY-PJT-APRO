// 예영 BE (GET /robots) 미구현 시 사용하는 폴백 로봇 목록.
// 시드(`seed.py`) 기준 robot1(id=1, idle) 한 대를 가정한다.
//
// BE 머지 후에는 useRobots 가 성공 응답을 주므로 이 상수는 자동으로 사용되지 않는다.
// 시드 구성이 바뀌면 여기만 갱신하면 SlotsPage / OverviewPage 등 모든 소비자가 따라간다.
import type { RobotListItem } from '@/types/api';

export const FALLBACK_ROBOTS: readonly RobotListItem[] = [
  { robot_id: 1, robot_code: 'robot1', status: 'idle' },
];
