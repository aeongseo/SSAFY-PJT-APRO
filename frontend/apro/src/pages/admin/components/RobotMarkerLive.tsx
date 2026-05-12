// 단일 로봇에 대해 WS 위치/상태 구독 후 RobotMarker 를 렌더링.
//
// 부모(SlotsPage) 가 추적할 로봇 id 와 표시용 code 를 prop 으로 전달.
// WS 연결 직후 서버가 초기 push 1건 보내므로 별도 초기 fetch 불필요.
import { useRobotLocation } from '@/hooks/useRobotLocation';
import { useRobotStatus } from '@/hooks/useRobotStatus';
import RobotMarker from '@/components/map/RobotMarker';

interface Props {
  robotId: number;
  robotCode?: string;
}

export default function RobotMarkerLive({ robotId, robotCode }: Props) {
  const location = useRobotLocation(robotId);
  const status = useRobotStatus(robotId);

  if (!location) return null;
  return (
    <RobotMarker
      pos_x={location.pos_x}
      pos_y={location.pos_y}
      heading={location.heading}
      robotCode={robotCode}
      status={status?.status}
    />
  );
}
