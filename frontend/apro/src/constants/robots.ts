// BE 미구현 또는 응답 실패 시 사용하는 폴백 로봇 목록.
// 두 로봇이 항상 한 쌍으로 운영되며, robot.pair_robot_id 는 partner robot 의 id 를
// 가리킨다 (자기참조 FK, UNIQUE 제약).
//
// BE 머지 후에는 useRobots 가 성공 응답을 주므로 이 상수는 사용되지 않는다.
// 시드 구성이 바뀌면 여기만 갱신하면 SlotsPage / OverviewPage 등 모든 소비자가 따라간다.
import type { RobotListItem } from '@/types/api';

export const FALLBACK_ROBOTS: readonly RobotListItem[] = [
  { robot_id: 1, robot_code: 'robot1A', status: 'idle', pair_robot_id: 2 },
  { robot_id: 2, robot_code: 'robot1B', status: 'idle', pair_robot_id: 1 },
];
