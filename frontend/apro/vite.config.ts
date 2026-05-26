/// <reference types="vitest" />
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import svgr from 'vite-plugin-svgr'

export default defineConfig({
  plugins: [react(), svgr()],
  server: {
    port: 5173,
    proxy: {
      // 모든 백엔드 호출(REST + WebSocket)이 /api/v1 프리픽스 하에 통일돼 있다 (BE-262).
      // Vite 는 /api 로 시작하는 요청을 그대로(rewrite 없이) 백엔드로 포워딩한다.
      // ws: true 옵션으로 WebSocket 업그레이드 핸드셰이크도 같은 프록시로 처리한다.
      '/api': {
        target: 'http://localhost:8000',
        changeOrigin: true,
        ws: true,
      },
    },
  },
  resolve: {
    alias: {
      '@': '/src',
    },
  },
  // vitest 설정 (INFRA-282).
  // jsdom 환경에서 React 컴포넌트 단위 테스트 실행.
  test: {
    globals: true,
    environment: 'jsdom',
    setupFiles: ['./src/test/setup.ts'],
    css: false,
    // node_modules / dist / build 산출물은 테스트 대상 외.
    exclude: ['node_modules', 'dist', 'build'],
  },
})
