import { Outlet } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { LogOut, Droplets } from 'lucide-react';

const CourierLayout = () => {
  const { user, logout } = useAuth();

  return (
    <div className="flex min-h-dvh flex-col bg-gray-100">
      <header className="sticky top-0 z-20 flex items-center justify-between bg-blue-700 px-4 py-3 text-white shadow-md">
        <div className="flex min-w-0 items-center gap-2">
          <Droplets className="h-6 w-6 shrink-0" aria-hidden />
          <div className="min-w-0">
            <h1 className="text-base font-bold leading-tight">Driver App</h1>
            {user && <p className="truncate text-xs text-blue-100">{user.full_name}</p>}
          </div>
        </div>
        <button onClick={logout} aria-label="Sign out"
          className="flex h-11 w-11 items-center justify-center rounded-full bg-blue-800 hover:bg-blue-900 focus-visible:outline-2 focus-visible:outline-white">
          <LogOut className="h-5 w-5" aria-hidden />
        </button>
      </header>
      {/* extra bottom padding so content is never hidden behind the fixed tab bar */}
      <main className="mx-auto w-full max-w-md flex-1 p-4 pb-28"><Outlet /></main>
    </div>
  );
};

export default CourierLayout;
