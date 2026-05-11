import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import svgr from 'vite-plugin-svgr'

export default defineConfig({
  plugins: [react(), svgr()],
  server: {
    port: 5173,
    proxy: {
      // 개발 환경에서 CORS 회피용 프록시.
      // FE는 /api/* 로 호출하면 Vite가 /api 를 제거하고 백엔드로 포워딩한다.
      // (백엔드 라우터는 /api 프리픽스 없이 /parking, /slots 등으로 정의돼 있음)
      '/api': {
        target: 'http://localhost:8000',
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/api/, ''),
      },
      // WebSocket 프록시. 동일한 origin으로 처리해 CORS 없이 동작.
      '/ws': {
        target: 'ws://localhost:8000',
        ws: true,
        changeOrigin: true,
      },
    },
  },
  resolve: {
    alias: {
      '@': '/src',
    },
  },
})