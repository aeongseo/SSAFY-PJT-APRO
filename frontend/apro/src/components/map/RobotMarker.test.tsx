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
  it('translate / rotate 가 props 좌표·heading 으로 적용된다', () => {
    const { container } = renderInSvg(
      <RobotMarker pos_x={240} pos_y={180} heading={Math.PI / 2} status="moving" />
    );
    const g = container.querySelector('g');
    expect(g).not.toBeNull();
    const transform = g!.getAttribute('style') ?? '';
    expect(transform).toContain('translate(240px, 180px)');
    // 90도 회전이 90 으로 노출
    expect(transform).toMatch(/rotate\(90/);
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
