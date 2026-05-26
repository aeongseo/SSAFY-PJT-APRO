import { Route, Routes } from 'react-router-dom';

import AdminLayout from './pages/admin/AdminLayout';
import KioskLayout from './pages/kiosk/KioskLayout';

function App() {
  return (
    <Routes>
      {/* Kiosk — / 와 /kiosk/* 모두 키오스크 라우팅으로 위임 */}
      <Route path="/" element={<KioskLayout />} />
      <Route path="/kiosk/*" element={<KioskLayout />} />

      {/* Admin — 추후 Phase 2 에서 구현 */}
      <Route path="/admin/*" element={<AdminLayout />} />
    </Routes>
  );
}

export default App;
