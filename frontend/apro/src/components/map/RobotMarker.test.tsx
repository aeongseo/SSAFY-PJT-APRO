// RobotMarker 단위 테스트 (INFRA-282).
//
// 좌표·회전·라벨이 props 대로 SVG 에 렌더링되는지 검증.
import { describe, expect, it } from 'vitest';
import { render } from '@testing-library/react';

import RobotMarker from './RobotMarker';

function renderInSvg(ui: React.ReactNode) {
  // <g> 컴포넌트는 SVG 컨텍스트가 필요해 컨테이너로 감싼다.
  return render(<svg>{ui}</svg>);
}

describe('RobotMarker', () => {
  it('translate / rotate 가 props 좌표·heading 으로 적용된다 (SVG y 축 반전 보정)', () => {
    const { container } = renderInSvg(
      <RobotMarker pos_x={-1.575} pos_y={0.875} heading={Math.PI / 2} status="moving" />
    );
    const g = container.querySelector('g');
    expect(g).not.toBeNull();
    // SVG transform 속성에 m 단위 user-unit 으로 들어간다.
    // world y 양수 = 위쪽 → SVG y 양수가 아래쪽이라 pos_y 부호 반전.
    // 회전각도 같은 이유로 반전 (CCW world → CW screen 보정).
    const transform = g!.getAttribute('transform') ?? '';
    expect(transform).toContain('translate(-1.575 -0.875)');
    // heading π/2 (90도) → 반전되어 -90 으로 노출
    expect(transform).toMatch(/rotate\(-90/);
  });

  it('robotCode 가 주어지면 text 라벨이 렌더링된다', () => {
    const { container } = renderInSvg(
      <RobotMarker pos_x={0} pos_y={0} heading={0} robotCode="robot1" />
    );
    expect(container.querySelector('text')?.textContent).toBe('robot1');
  });

  it('onClick 미지정 시 pointerEvents=none', () => {
    const { container } = renderInSvg(
      <RobotMarker pos_x={0} pos_y={0} heading={0} />
    );
    const g = container.querySelector('g');
    expect(g!.getAttribute('style')).toContain('pointer-events: none');
  });

  it('onClick 지정 시 pointerEvents=auto + cursor=pointer', () => {
    const { container } = renderInSvg(
      <RobotMarker pos_x={0} pos_y={0} heading={0} onClick={() => {}} />
    );
    const style = container.querySelector('g')!.getAttribute('style')!;
    expect(style).toContain('pointer-events: auto');
    expect(style).toContain('cursor: pointer');
  });
});
