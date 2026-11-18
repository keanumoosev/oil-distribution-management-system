import { Outlet } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { LogOut, Package } from 'lucide-react';

const CourierLayout = () => {
  const { logout } = useAuth();

  return (
    <div className="min-h-screen bg-gray-100 flex flex-col">
      <header className="bg-blue-600 text-white shadow-md p-4 flex justify-between items-center">
        <div className="flex items-center">
          <Package className="mr-2 h-6 w-6" />
          <h1 className="text-lg font-bold">Driver App</h1>
        </div>
        <button onClick={logout} className="p-2 bg-blue-700 rounded-full hover:bg-blue-800">
          <LogOut className="h-5 w-5" />
        </button>
      </header>
      <main className="flex-1 w-full max-w-md mx-auto p-4">
        <Outlet />
      </main>
    </div>
  );
};

export default CourierLayout;