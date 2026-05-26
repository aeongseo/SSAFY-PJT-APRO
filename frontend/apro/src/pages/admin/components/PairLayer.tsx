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
import CarBetweenRobots from '@/components/map/CarBetweenRobots';
import RobotMarker from '@/components/map/RobotMarker';
import type { ParkingMapBounds } from '@/components/map/ParkingMap';
import RobotPathOverlay from '@/components/map/RobotPathOverlay';
import RobotPopover from '@/components/map/RobotPopover';
import { ROBOT_STATUS_META } from '@/constants/robotStatus';
import { useRobotLocation } from '@/hooks/useRobotLocation';
import { useRobotStatus } from '@/hooks/useRobotStatus';
import { usePairCarrying } from '@/hooks/usePairCarrying';
import type { RobotListItem } from '@/types/api';

interface Props {
  /** 페어를 구성하는 로봇 (보통 2대, 단독 1대 폴백도 허용). */
  robots: RobotListItem[];
  /** ParkingMap 현재 viewBox 경계 — 팝오버 자동 뒤집기에 사용. zoom/pan 따라 변함. */
  bounds: ParkingMapBounds;
  /** 풀맵 기준(zoom 1) bounds — 팝오버 사이즈를 zoom 에 따라 inverse-scale 하기 위해 사용. */
  baseBounds: ParkingMapBounds;
  /** 현재 팝오버가 열려 있는 로봇 id (없으면 null). */
  selectedRobotId: number | null;
  /** 마커 클릭 시 부모에게 선택 변경을 알린다. */
  onSelectRobot: (robotId: number) => void;
  /** 팝오버 닫기. */
  onClosePopover: () => void;
}

export default function PairLayer({
  robots,
  bounds,
  baseBounds,
  selectedRobotId,
  onSelectRobot,
  onClosePopover,
}: Props) {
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

  // 운반 중에는 로봇 마커 색을 amber 톤으로 통일해 차량을 들고 있음을 표현한다.
  // (별도 차량 박스 시각화는 제거됨 — 페어 마커 자체로 운반 상태를 나타낸다.)
  const leaderEffectiveStatus = carrying
    ? 'lifting'
    : (leaderStatus?.status ?? leader?.status);
  const followerEffectiveStatus = carrying
    ? 'lifting'
    : (followerStatus?.status ?? follower?.status);

  return (
    <>
      {/* 경로 — 마커보다 먼저 렌더해서 마커가 위에 위치 */}
      <RobotPathOverlay path={path} location={leaderLocation} />

      {/* 운반 중 — 두 로봇 사이에 차량 SVG. 마커보다 먼저 렌더해 마커가 위로 올라온다.
          colorKey 는 leader.robot_id (TaskDetailResponse 에 record_id 가 없어 task 단위
          색 매칭 불가 — 같은 페어는 같은 색으로 유지되는 정도로 만족). */}
      {carrying && leaderLocation && followerLocation && (
        <CarBetweenRobots
          leaderX={leaderLocation.pos_x}
          leaderY={leaderLocation.pos_y}
          followerX={followerLocation.pos_x}
          followerY={followerLocation.pos_y}
          colorKey={leader?.robot_id}
        />
      )}

      {/* 로봇 마커 — 위치 미수신이면 표시 안 함. 클릭 시 팝오버 표시. */}
      {leader && leaderLocation && (
        <RobotMarker
          pos_x={leaderLocation.pos_x}
          pos_y={leaderLocation.pos_y}
          heading={leaderLocation.heading}
          robotCode={leader.robot_code}
          status={leaderEffectiveStatus}
          onClick={() => onSelectRobot(leader.robot_id)}
        />
      )}
      {follower && followerLocation && (
        <RobotMarker
          pos_x={followerLocation.pos_x}
          pos_y={followerLocation.pos_y}
          heading={followerLocation.heading}
          robotCode={follower.robot_code}
          status={followerEffectiveStatus}
          onClick={() => onSelectRobot(follower.robot_id)}
        />
      )}

      {/* 팝오버 — 선택된 로봇이 이 페어 안에 있고 위치 정보가 있을 때 표시.
          마커보다 뒤에 렌더해야 마커 위로 올라온다. */}
      {leader && leaderLocation && selectedRobotId === leader.robot_id && (
        <RobotPopover
          pos_x={leaderLocation.pos_x}
          pos_y={leaderLocation.pos_y}
          heading={leaderLocation.heading}
          robotCode={leader.robot_code}
          statusLabel={
            leaderEffectiveStatus
              ? ROBOT_STATUS_META[leaderEffectiveStatus].label
              : '알 수 없음'
          }
          statusColor={
            leaderEffectiveStatus
              ? ROBOT_STATUS_META[leaderEffectiveStatus].text
              : 'text-slate-400'
          }
          taskId={leaderStatus?.task_id ?? null}
          bounds={bounds}
          baseBounds={baseBounds}
          onClose={onClosePopover}
          onDetail={() => navigate(`/admin/robots/${leader.robot_id}`)}
        />
      )}
      {follower && followerLocation && selectedRobotId === follower.robot_id && (
        <RobotPopover
          pos_x={followerLocation.pos_x}
          pos_y={followerLocation.pos_y}
          heading={followerLocation.heading}
          robotCode={follower.robot_code}
          statusLabel={
            followerEffectiveStatus
              ? ROBOT_STATUS_META[followerEffectiveStatus].label
              : '알 수 없음'
          }
          statusColor={
            followerEffectiveStatus
              ? ROBOT_STATUS_META[followerEffectiveStatus].text
              : 'text-slate-400'
          }
          taskId={followerStatus?.task_id ?? null}
          bounds={bounds}
          baseBounds={baseBounds}
          onClose={onClosePopover}
          onDetail={() => navigate(`/admin/robots/${follower.robot_id}`)}
        />
      )}
    </>
  );
}
