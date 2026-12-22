import { BrowserRouter as Router, Routes, Route, Navigate } from 'react-router-dom';
import { AuthProvider, useAuth } from './context/AuthContext';
import { FeedbackProvider } from './components/Feedback';
import Login from './pages/Login';
import DashboardLayout from './layouts/DashboardLayout';
import Dashboard from './pages/Dashboard';
import Inventory from './pages/Inventory';
import Orders from './pages/Orders';
import Customers from './pages/Customers';
import MapView from './pages/Map';
import AuditLog from './pages/AuditLog';
// NEW IMPORTS:
import CourierLayout from './layouts/CourierLayout';
import CourierApp from './pages/CourierApp';

const ProtectedRoute = ({ children, allowedRoles }: { children: React.ReactNode, allowedRoles?: string[] }) => {
  const { user, isLoading } = useAuth();
  if (isLoading) return <div role="status" className="flex min-h-dvh items-center justify-center text-gray-600">Loading...</div>;
  if (!user) return <Navigate to="/login" replace />;
  if (allowedRoles && !allowedRoles.includes(user.role)) return <div role="alert" className="flex min-h-dvh items-center justify-center font-medium text-red-700">Unauthorized</div>;
  return <>{children}</>;
};

function App() {
  return (
    <AuthProvider>
      <FeedbackProvider>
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

          {/* Admin only */}
          <Route path="/audit-log" element={<ProtectedRoute allowedRoles={['admin']}><DashboardLayout /></ProtectedRoute>}>
            <Route index element={<AuditLog />} />
          </Route>

          {/* Courier Mobile Route */}
          <Route path="/courier" element={<ProtectedRoute allowedRoles={['courier', 'admin']}><CourierLayout /></ProtectedRoute>}>
            <Route index element={<CourierApp />} />
          </Route>
        </Routes>
      </Router>
      </FeedbackProvider>
    </AuthProvider>
  );
}

export default App;