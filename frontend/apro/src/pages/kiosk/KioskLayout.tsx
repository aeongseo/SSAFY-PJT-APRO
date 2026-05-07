import { Outlet } from 'react-router-dom';

export default function KioskLayout() {
  return (
    <div className="min-h-screen bg-zinc-950 text-white flex items-center justify-center p-6">
      <div className="w-full max-w-[1080px] mx-auto">
        <Outlet />
      </div>
    </div>
  );
}