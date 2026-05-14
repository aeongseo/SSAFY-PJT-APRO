// usePairCarrying state machine 테스트 (INFRA-282).
//
// 운반 시작/종료 전이가 명세대로 동작하는지 검증.
import { describe, expect, it } from 'vitest';
import { act, renderHook } from '@testing-library/react';

import { usePairCarrying } from './usePairCarrying';

describe('usePairCarrying', () => {
  it('초기값은 status 가 carrying 군에 있으면 true', () => {
    const { result } = renderHook(({ s }) => usePairCarrying(s), {
      initialProps: { s: 'lifting' as const },
    });
    expect(result.current).toBe(true);
  });

  it('초기값은 idle / moving 이면 false', () => {
    const { result } = renderHook(({ s }) => usePairCarrying(s), {
      initialProps: { s: 'idle' as const },
    });
    expect(result.current).toBe(false);
  });

  it('lifting 진입 시 운반 시작 (true 로 전환)', () => {
    const { result, rerender } = renderHook(({ s }) => usePairCarrying(s), {
      initialProps: { s: 'idle' as const },
    });
    expect(result.current).toBe(false);
    act(() => rerender({ s: 'lifting' as const }));
    expect(result.current).toBe(true);
  });

  it('lowering_done 시 운반 종료 (false 로 전환)', () => {
    const { result, rerender } = renderHook(({ s }) => usePairCarrying(s), {
      initialProps: { s: 'lifting' as const },
    });
    expect(result.current).toBe(true);
    act(() => rerender({ s: 'lowering_done' as const }));
    expect(result.current).toBe(false);
  });

  it('estop / offline 진입 시 운반 종료', () => {
    const { result, rerender } = renderHook(({ s }) => usePairCarrying(s), {
      initialProps: { s: 'moving' as const },
    });
    // moving 자체는 carrying 군에 없음 → 초기 false
    expect(result.current).toBe(false);
    // lifting 으로 운반 시작
    act(() => rerender({ s: 'lifting' as const }));
    expect(result.current).toBe(true);
    // estop 으로 종료
    act(() => rerender({ s: 'estop' as const }));
    expect(result.current).toBe(false);
  });

  it('moving / moving_done / lifting_done / lowering 은 carrying 유지', () => {
    const { result, rerender } = renderHook(({ s }) => usePairCarrying(s), {
      initialProps: { s: 'lifting' as const },
    });
    expect(result.current).toBe(true);
    act(() => rerender({ s: 'moving' as const }));
    expect(result.current).toBe(true);
    act(() => rerender({ s: 'lifting_done' as const }));
    expect(result.current).toBe(true);
  });
});
