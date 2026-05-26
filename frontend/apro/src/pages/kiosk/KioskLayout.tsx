import { useEffect } from 'react';
import { Route, Routes } from 'react-router-dom';

import KioskHome from './KioskHome';
import KioskEntry from './KioskEntry';
import KioskExit from './KioskExit';

export default function KioskLayout() {
  // 키오스크 라우트는 라이트 모드 — 어드민에서 넘어왔을 때를 대비해 'dark' 클래스 제거 보장.
  // AdminLayout 이 unmount 되며 정리하긴 하지만, 직접 진입(URL 입력 등)에도 동작하도록 명시.
  useEffect(() => {
    document.documentElement.classList.remove('dark');
  }, []);

  return (
    <Routes>
      <Route index element={<KioskHome />} />
      <Route path="entry" element={<KioskEntry />} />
      <Route path="exit" element={<KioskExit />} />
    </Routes>
  );
}
