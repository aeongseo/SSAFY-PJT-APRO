// 한 페어(로봇 2대)에 대한 슬롯 맵 오버레이.
//
// 두 로봇 각각의 위치/상태/태스크를 구독하고:
//   - 각자 RobotMarker 렌더링
//   - leader 의 path 를 RobotPathOverlay 로 렌더링 (페어는 같은 경로 공유)
//   - 운반 중일 때 VehicleBox 표시
//
// "leader" 는 페어 중 robot_id 가 작은 쪽으로 정한다 (임의 규칙 — BE 가 명시적
// leader 컬럼을 노출하면 그 값으로 변경 가능).
import { useMemo } from 'react';
import { useNavigate } from 'react-router-dom';

import { useTaskDetail } from '@/api/task';
import RobotMarker from '@/components/map/RobotMarker';
import RobotPathOverlay from '@/components/map/RobotPathOverlay';
import VehicleBox from '@/components/map/VehicleBox';
import { useRobotLocation } from '@/hooks/useRobotLocation';
import { useRobotStatus } from '@/hooks/useRobotStatus';
import { usePairCarrying } from '@/hooks/usePairCarrying';
import type { RobotListItem } from '@/types/api';

interface Props {
  /** 페어를 구성하는 로봇 (보통 2대, 단독 1대 폴백도 허용). */
  robots: RobotListItem[];
}

export default function PairLayer({ robots }: Props) {
  const navigate = useNavigate();

  // leader = robot_id 작은 쪽. robots 배열 ref 가 바뀌지 않으면 캐시.
  const sorted = useMemo(
    () => [...robots].sort((a, b) => a.robot_id - b.robot_id),
    [robots],
  );
  const leader = sorted[0];
  const follower = sorted[1]; // 페어 정상이면 존재, 단독 폴백이면 undefined

  // leader 구독
  const leaderLocation = useRobotLocation(leader?.robot_id);
  const leaderStatus = useRobotStatus(leader?.robot_id);
  const leaderTask = useTaskDetail(leaderStatus?.task_id ?? null);
  const path = leaderTask.data?.path ?? null;

  // follower 구독 (페어 정상 케이스)
  const followerLocation = useRobotLocation(follower?.robot_id);
  const followerStatus = useRobotStatus(follower?.robot_id);

  // 운반 중 판정 — leader status 기준 (페어는 동기화 가정)
  const carrying = usePairCarrying(leaderStatus?.status ?? leader?.status);

  return (
    <>
      {/* 경로 — 마커보다 먼저 렌더해서 마커가 위에 위치 */}
      <RobotPathOverlay path={path} location={leaderLocation} />

      {/* 차량 박스 — 운반 중이고 두 로봇 모두 위치를 알 때만 */}
      {carrying && leaderLocation && followerLocation && (
        <VehicleBox
          a={{ pos_x: leaderLocation.pos_x, pos_y: leaderLocation.pos_y }}
          b={{ pos_x: followerLocation.pos_x, pos_y: followerLocation.pos_y }}
        />
      )}

      {/* 로봇 마커 — 위치 미수신이면 표시 안 함. 클릭 시 상세 페이지로 이동. */}
      {leader && leaderLocation && (
        <RobotMarker
          pos_x={leaderLocation.pos_x}
          pos_y={leaderLocation.pos_y}
          heading={leaderLocation.heading}
          robotCode={leader.robot_code}
          status={leaderStatus?.status ?? leader.status}
          onClick={() => navigate(`/admin/robots/${leader.robot_id}`)}
        />
      )}
      {follower && followerLocation && (
        <RobotMarker
          pos_x={followerLocation.pos_x}
          pos_y={followerLocation.pos_y}
          heading={followerLocation.heading}
          robotCode={follower.robot_code}
          status={followerStatus?.status ?? follower.status}
          onClick={() => navigate(`/admin/robots/${follower.robot_id}`)}
        />
      )}
    </>
  );
}
