import { Routes, Route } from 'react-router-dom';
import KioskLayout from './pages/kiosk/KioskLayout';
import AdminLayout from './pages/admin/AdminLayout';

function App() {
  return (
    <Routes>
      {/* Kiosk 화면 (고객이 보는 화면) */}
      <Route path="/" element={<KioskLayout />} />
      <Route path="/kiosk/*" element={<KioskLayout />} />

      {/* Admin 화면 (관리자 화면) */}
      <Route path="/admin/*" element={<AdminLayout />} />
    </Routes>
  );
}

export default App;