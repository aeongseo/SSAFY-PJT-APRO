// 맵 위 로봇 마커.
//
// WebSocket 위치 메시지가 일정 간격(수십~수백 ms)으로 들어오므로
// SVG transform 에 CSS transition 을 걸어 부드럽게 보간 표시한다.
//
// onClick prop 이 주어지면 마커가 클릭 가능 (커서 변경 + 이벤트 전달).
// 미지정 시 pointer-events: none 으로 슬롯 클릭에 영향을 주지 않는다.
import { useEffect, useRef, useState } from 'react';

import { ROBOT_STATUS_META } from '@/constants/robotStatus';
import type { RobotStatus } from '@/types/api';

interface Props {
  pos_x: number;
  pos_y: number;
  heading: number; // 라디안
  robotCode?: string;
  status?: RobotStatus | null;
  onClick?: () => void;
}

export default function RobotMarker({
  pos_x,
  pos_y,
  heading,
  robotCode,
  status,
  onClick,
}: Props) {
  // SVG y 축은 아래쪽 양수, world y 는 위쪽 양수 → translate y 와 회전각 모두 부호 반전.
  const rawDeg = -(heading * 180) / Math.PI;

  // [SM-308] heading ±π 경계에서 한바퀴 회전하는 visual artifact 방지.
  // 서버가 yaw 를 ±π 로 wrap 해 보내면 prev=179°, next=-179° 같은 점프 → CSS transition 이
  // 358° 회전. 누적 unwrap 으로 연속 deg 유지.
  const prevRawRef = useRef<number>(rawDeg);
  const continuousRef = useRef<number>(rawDeg);
  const [deg, setDeg] = useState<number>(rawDeg);
  useEffect(() => {
    let delta = rawDeg - prevRawRef.current;
    while (delta > 180) delta -= 360;
    while (delta < -180) delta += 360;
    continuousRef.current += delta;
    prevRawRef.current = rawDeg;
    setDeg(continuousRef.current);
  }, [rawDeg]);
  const colorClass = status ? ROBOT_STATUS_META[status].fill : 'fill-slate-400';
  const clickable = onClick != null;

  return (
    <g
      onClick={
        onClick
          ? (e) => {
              // 배경 클릭(팝오버 닫기) 핸들러에 버블링되지 않도록 중단.
              e.stopPropagation();
              onClick();
            }
          : undefined
      }
      transform={`translate(${pos_x} ${-pos_y}) rotate(${deg})`}
      style={{
        transition: 'transform 300ms linear',
        // 클릭 핸들러가 없으면 슬롯 클릭이 통과되도록 pointer-events 차단.
        // 클릭 가능한 경우 cursor 도 함께 표시.
        pointerEvents: clickable ? 'auto' : 'none',
        cursor: clickable ? 'pointer' : undefined,
      }}
    >
      {/* 실 로봇 외형 매칭:
          - 단일 + path 본체 (세로/가로 막대 겹침 X)
          - 4 메카넘 휠 — 바운딩 박스 4 코너 (NE/SE/SW/NW), 대각 stripe 표현
          - 중앙 LiDAR / 카메라 큐브
          - 전방 표시 chevron (방향성 표현 — 리프트 포크는 차량 측 리프팅이라 마커엔 미포함)
          그리는 순서: 휠(맨 아래) → + 본체 → 센서 → chevron(맨 위). */}

      {/* 4 메카넘 휠 — 검은 본체(크게) + 얇은 노란 대각 stripe 여러 개.
          크기: 폭 0.13 × 높이 0.07. 스트라이프: 각 휠당 4개, 두께 0.008.
          X-패턴 롤러: NW="/" · NE="\" · SW="\" · SE="/" */}
      {(() => {
        // 휠 박스: 가로 0.13 × 세로 0.07. 모든 stripe 는 박스 안에 완전히 들어오도록
        // x/y margin 을 두고 stripe 길이/간격을 박스 폭에 맞춰 계산.
        const WHEEL_W = 0.13;
        const WHEEL_H = 0.07;
        const STRIPE_COUNT = 4;
        const STRIPE_LEN = 0.05;         // 대각 stripe 의 x 방향 span
        const STRIPE_MARGIN_X = 0.01;    // 좌우 padding
        const STRIPE_MARGIN_Y = 0.01;    // 상하 padding
        const STRIPE_W = 0.008;
        const STRIPE_COLOR = 'rgb(250 204 21)';
        // stripe 들이 박스 안 [MARGIN_X, W - MARGIN_X - LEN] 범위에 균등 분포.
        const STRIPE_START_OFFSET = STRIPE_MARGIN_X;
        const STRIPE_GAP =
          STRIPE_COUNT > 1
            ? (WHEEL_W - 2 * STRIPE_MARGIN_X - STRIPE_LEN) / (STRIPE_COUNT - 1)
            : 0;

        // 휠별 (x0, y0) + stripe 방향 정의.
        type Slash = '/' | '\\';
        const wheels: { x0: number; y0: number; slash: Slash }[] = [
          { x0: -0.205, y0: -0.20, slash: '/' }, // NW (FL)
          { x0:  0.075, y0: -0.20, slash: '\\' }, // NE (FR)
          { x0: -0.205, y0:  0.13, slash: '\\' }, // SW (RL)
          { x0:  0.075, y0:  0.13, slash: '/' }, // SE (RR)
        ];

        return wheels.map((w, wi) => (
          <g key={wi}>
            <rect
              x={w.x0}
              y={w.y0}
              width={WHEEL_W}
              height={WHEEL_H}
              rx={0.012}
              className="fill-slate-900"
            />
            {Array.from({ length: STRIPE_COUNT }).map((_, si) => {
              const xStart = w.x0 + STRIPE_START_OFFSET + si * STRIPE_GAP;
              const xEnd = xStart + STRIPE_LEN;
              const yTop = w.y0 + STRIPE_MARGIN_Y;
              const yBot = w.y0 + WHEEL_H - STRIPE_MARGIN_Y;
              const [x1, y1, x2, y2] =
                w.slash === '/'
                  ? [xStart, yBot, xEnd, yTop] // bottom-left → top-right
                  : [xStart, yTop, xEnd, yBot]; // top-left → bottom-right
              return (
                <line
                  key={si}
                  x1={x1}
                  y1={y1}
                  x2={x2}
                  y2={y2}
                  stroke={STRIPE_COLOR}
                  strokeWidth={STRIPE_W}
                  strokeLinecap="round"
                />
              );
            })}
          </g>
        ));
      })()}

      {/* + 본체 — 단일 path (세로/가로 막대 겹침 X). 4 코너는 휠 위치라 비워둠.
          path: 중앙 큰 정사각형 + 4 방향 돌출 팔. */}
      <path
        d="M -0.06 -0.18 L 0.06 -0.18 L 0.06 -0.10 L 0.18 -0.10 L 0.18 0.10 L 0.06 0.10 L 0.06 0.18 L -0.06 0.18 L -0.06 0.10 L -0.18 0.10 L -0.18 -0.10 L -0.06 -0.10 Z"
        className={`${colorClass} stroke-white`}
        strokeWidth={0.015}
        strokeLinejoin="round"
      />

      {/* 중앙 센서 모듈 (LiDAR / 카메라) */}
      <rect x={-0.04} y={-0.04} width={0.08} height={0.08} rx={0.012}
        className="fill-slate-900" />
      <circle cx={0} cy={0} r={0.022} className="fill-slate-700" />
      <circle cx={0} cy={0} r={0.01} className="fill-white" />

      {/* 전방 chevron — local +x (heading 방향) 끝에 작은 삼각형. */}
      <polygon points="0.10,-0.035 0.15,0 0.10,0.035" className="fill-white" />

      {/* robotCode 라벨 — 마커 위쪽에 작게. 회전 보정해 항상 똑바로 표시. */}
      {robotCode && (
        <text
          x={0}
          y={-0.24}
          textAnchor="middle"
          dominantBaseline="middle"
          transform={`rotate(${-deg} 0 -0.24)`}
          className="fill-white"
          fontSize={0.11}
          fontWeight="bold"
          pointerEvents="none"
        >
          {robotCode}
        </text>
      )}
    </g>
  );
}
