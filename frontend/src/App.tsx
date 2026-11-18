import { BrowserRouter as Router, Routes, Route, Navigate } from 'react-router-dom';
import { AuthProvider, useAuth } from './context/AuthContext';
import Login from './pages/Login';
import DashboardLayout from './layouts/DashboardLayout';
import Dashboard from './pages/Dashboard';
import Inventory from './pages/Inventory';
import Orders from './pages/Orders';
import Customers from './pages/Customers';
import MapView from './pages/Map';
// NEW IMPORTS:
import CourierLayout from './layouts/CourierLayout';
import CourierApp from './pages/CourierApp';

const ProtectedRoute = ({ children, allowedRoles }: { children: React.ReactNode, allowedRoles?: string[] }) => {
  const { user, isLoading } = useAuth();
  if (isLoading) return <div className="flex h-screen items-center justify-center">Loading...</div>;
  if (!user) return <Navigate to="/login" replace />;
  if (allowedRoles && !allowedRoles.includes(user.role)) return <div className="flex h-screen items-center justify-center text-red-500">Unauthorized</div>;
  return <>{children}</>;
};

function App() {
  return (
    <AuthProvider>
      <Router>
        <Routes>
          <Route path="/login" element={<Login />} />
          
          {/* Admin & Employee Routes */}
          <Route path="/" element={<ProtectedRoute allowedRoles={['admin', 'employee']}><DashboardLayout /></ProtectedRoute>}>
            <Route index element={<Dashboard />} />
            <Route path="inventory" element={<Inventory />} />
            <Route path="orders" element={<Orders />} />
            <Route path="customers" element={<Customers />} />
            <Route path="map" element={<MapView />} />
          </Route>

          {/* Courier Mobile Route */}
          <Route path="/courier" element={<ProtectedRoute allowedRoles={['courier', 'admin']}><CourierLayout /></ProtectedRoute>}>
            <Route index element={<CourierApp />} />
          </Route>
        </Routes>
      </Router>
    </AuthProvider>
  );
}

export default App;