import React from 'react'
import ReactDOM from 'react-dom/client'
import App from './App.tsx'
import './index.css'                    // Tailwind 적용

import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { ReactQueryDevtools } from '@tanstack/react-query-devtools'
import { BrowserRouter } from 'react-router-dom'
import { Toaster } from 'sonner'

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      refetchOnWindowFocus: false,
      staleTime: 1000 * 60 * 5,   // 5분 동안 캐싱
    },
  },
})

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <App />
      </BrowserRouter>
      <ReactQueryDevtools initialIsOpen={false} />
      {/* 전역 토스트 — html.dark 클래스 따라 자동 테마 전환 (AdminLayout/KioskLayout 가 토글) */}
      <Toaster richColors position="top-right" />
    </QueryClientProvider>
  </React.StrictMode>
)