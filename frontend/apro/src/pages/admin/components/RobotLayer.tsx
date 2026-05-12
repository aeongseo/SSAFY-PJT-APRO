// SlotsPage 의 슬롯 맵에 단일 로봇 관련 모든 오버레이를 렌더링하는 컨테이너.
//
// 이 컴포넌트가 로봇당 location / status WS 구독을 1회씩만 수행하고,
// 자식 오버레이(경로, 마커) 들에 props 로 데이터를 내려보낸다.
// 이전에는 RobotMarkerLive 와 RobotPathOverlay 가 각자 같은 채널을 중복 구독했다.
import { useTaskDetail } from '@/api/task';
import RobotMarker from '@/components/map/RobotMarker';
import RobotPathOverlay from '@/components/map/RobotPathOverlay';
import { useRobotLocation } from '@/hooks/useRobotLocation';
import { useRobotStatus } from '@/hooks/useRobotStatus';
import type { RobotListItem } from '@/types/api';

interface Props {
  robot: RobotListItem;
}

export default function RobotLayer({ robot }: Props) {
  const location = useRobotLocation(robot.robot_id);
  const status = useRobotStatus(robot.robot_id);

  // 현재 태스크의 path 를 가져오기 위한 단일 HTTP 쿼리.
  // task_id 변경 시 React Query 가 자동으로 새 fetch 실행.
  const taskQuery = useTaskDetail(status?.task_id ?? null);
  const path = taskQuery.data?.path ?? null;

  return (
    <>
      {/* 경로 — 마커보다 먼저 렌더해서 마커가 위에 위치 */}
      <RobotPathOverlay path={path} location={location} />

      {/* 마커 — 위치 미수신이면 표시 안 함 */}
      {location && (
        <RobotMarker
          pos_x={location.pos_x}
          pos_y={location.pos_y}
          heading={location.heading}
          robotCode={robot.robot_code}
          status={status?.status}
        />
      )}
    </>
  );
}
