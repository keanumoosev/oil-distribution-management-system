import { useEffect, useState } from 'react';
import { api } from '../services/api';
import { Package, AlertTriangle } from 'lucide-react';

const Dashboard = () => {
  const [inventory, setInventory] = useState<any[]>([]);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    const fetchStats = async () => {
      try {
        const invRes = await api.get('/inventory');
        setInventory(invRes.data);
      } catch (error) {
        console.error("Failed to fetch dashboard data", error);
      } finally {
        setIsLoading(false);
      }
    };
    fetchStats();
  }, []);

  if (isLoading) return <div>Loading dashboard...</div>;

  const lowStockItems = inventory.filter(i => i.available_quantity < 10);

  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-bold text-gray-900">Overview</h1>
      
      {/* Stat Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <div className="rounded-lg border border-gray-200 bg-white p-6 shadow-sm">
          <div className="flex items-center text-gray-500">
            <Package className="mr-2 h-5 w-5 text-blue-500" />
            Total Inventory Items
          </div>
          <p className="mt-2 text-3xl font-bold text-gray-900">{inventory.length}</p>
        </div>
        
        <div className="rounded-lg border border-gray-200 bg-white p-6 shadow-sm">
          <div className="flex items-center text-gray-500">
            <AlertTriangle className="mr-2 h-5 w-5 text-amber-500" />
            Low Stock Alerts
          </div>
          <p className="mt-2 text-3xl font-bold text-gray-900">{lowStockItems.length}</p>
        </div>
      </div>

      {/* Low Stock Table */}
      <div className="rounded-lg border border-gray-200 bg-white shadow-sm">
        <div className="border-b border-gray-200 px-6 py-4">
          <h2 className="text-lg font-medium text-gray-900">Low Stock Products</h2>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm text-gray-500">
            <thead className="bg-gray-50 text-xs uppercase text-gray-700">
              <tr>
                <th className="px-6 py-3">Product</th>
                <th className="px-6 py-3">Location</th>
                <th className="px-6 py-3 text-right">Available Qty</th>
              </tr>
            </thead>
            <tbody>
              {lowStockItems.length === 0 ? (
                <tr>
                  <td colSpan={3} className="px-6 py-4 text-center">All stock levels are healthy.</td>
                </tr>
              ) : (
                lowStockItems.map((item) => (
                  <tr key={item.id} className="border-b bg-white">
                    <td className="px-6 py-4 font-medium text-gray-900">
                      {item.product.name} ({item.product.unit_capacity}{item.product.unit_of_measure})
                    </td>
                    <td className="px-6 py-4">{item.location.name}</td>
                    <td className="px-6 py-4 text-right font-bold text-red-600">
                      {item.available_quantity}
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};

export default Dashboard;