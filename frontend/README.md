# frontend

React 단일 앱. 라우팅으로 **입차 키오스크**(`/kiosk`)와 **관리자 대시보드**(`/admin`)를 분리한다.

- 키오스크(ADR-0009 범위): 차량번호 입력 → 서버에 입차 요청 → 결과 안내.
- 관리자 대시보드: 주차장 실시간 맵, 로봇 `state` 스트림(WebSocket), 출차 지시 버튼.

스택(예정): Vite + React 19 + TypeScript + TailwindCSS + Zustand/TanStack Query.
