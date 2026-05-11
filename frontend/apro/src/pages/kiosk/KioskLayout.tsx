import { Route, Routes } from 'react-router-dom';

import KioskHome from './KioskHome';
import KioskEntry from './KioskEntry';
import KioskExit from './KioskExit';

export default function KioskLayout() {
  return (
    <Routes>
      <Route index element={<KioskHome />} />
      <Route path="entry" element={<KioskEntry />} />
      <Route path="exit" element={<KioskExit />} />
    </Routes>
  );
}
