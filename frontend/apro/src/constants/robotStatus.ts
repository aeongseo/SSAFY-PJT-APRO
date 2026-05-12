// 로봇 상태(RobotStatus) 별 표시 메타데이터 공유 모듈.
//
// 이전엔 RobotMarker / RobotStatusCardLive / RobotsPage / RobotDetailPage /
// RobotStatusTimeline 5개 파일에 각각 인라인으로 정의돼 있어 변경 시 누락 위험이 컸다.
// 한 곳에서 관리하고 컴포넌트는 필요한 키(label / text / dot / fill)만 골라 쓴다.
import type { RobotStatus } from '@/types/api';

export interface RobotStatusMeta {
  label: string;
  /** 텍스트 색깔용 Tailwind class (예: "text-sky-400") */
  text: string;
  /** 배지/점 배경용 Tailwind class (예: "bg-sky-400") */
  dot: string;
  /** SVG fill용 Tailwind class (예: "fill-sky-400") */
  fill: string;
}

export const ROBOT_STATUS_META: Record<RobotStatus, RobotStatusMeta> = {
  idle:          { label: '대기',       text: 'text-zinc-300',  dot: 'bg-zinc-400',  fill: 'fill-zinc-400'  },
  moving:        { label: '이동중',     text: 'text-sky-400',   dot: 'bg-sky-400',   fill: 'fill-sky-400'   },
  moving_done:   { label: '이동완료',   text: 'text-sky-300',   dot: 'bg-sky-300',   fill: 'fill-sky-300'   },
  lifting:       { label: '리프트중',   text: 'text-amber-400', dot: 'bg-amber-400', fill: 'fill-amber-400' },
  lifting_done:  { label: '리프트완료', text: 'text-amber-300', dot: 'bg-amber-300', fill: 'fill-amber-300' },
  lowering:      { label: '하강중',     text: 'text-amber-400', dot: 'bg-amber-400', fill: 'fill-amber-400' },
  lowering_done: { label: '하강완료',   text: 'text-amber-300', dot: 'bg-amber-300', fill: 'fill-amber-300' },
  estop:         { label: '비상정지',   text: 'text-rose-400',  dot: 'bg-rose-500',  fill: 'fill-rose-500'  },
  offline:       { label: '오프라인',   text: 'text-zinc-500',  dot: 'bg-zinc-600',  fill: 'fill-zinc-600'  },
};
