import { useEffect, useState } from 'react';
import { api } from '../services/api';
import { PackageSearch } from 'lucide-react';

const Inventory = () => {
  const [inventory, setInventory] = useState<any[]>([]);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    const fetchInventory = async () => {
      try {
        const response = await api.get('/inventory');
        setInventory(response.data);
      } catch (error) {
        console.error("Failed to fetch inventory", error);
      } finally {
        setIsLoading(false);
      }
    };
    fetchInventory();
  }, []);

  if (isLoading) return <div className="p-4 text-gray-500">Loading inventory...</div>;

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold text-gray-900">Inventory Management</h1>
        <button className="flex items-center rounded-md bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700">
          <PackageSearch className="mr-2 h-4 w-4" />
          Adjust Stock
        </button>
      </div>

      <div className="overflow-hidden rounded-lg border border-gray-200 bg-white shadow-sm">
        <table className="w-full text-left text-sm text-gray-500">
          <thead className="bg-gray-50 text-xs uppercase text-gray-700">
            <tr>
              <th className="px-6 py-4 font-medium">SKU / Product</th>
              <th className="px-6 py-4 font-medium">Location</th>
              <th className="px-6 py-4 text-right font-medium">Physical Qty</th>
              <th className="px-6 py-4 text-right font-medium text-amber-600">Reserved</th>
              <th className="px-6 py-4 text-right font-medium text-green-600">Available</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-200">
            {inventory.map((item) => (
              <tr key={item.id} className="hover:bg-gray-50">
                <td className="px-6 py-4">
                  <div className="font-medium text-gray-900">{item.product.name}</div>
                  <div className="text-xs text-gray-500">{item.product.sku} ({item.product.unit_capacity}{item.product.unit_of_measure})</div>
                </td>
                <td className="px-6 py-4">{item.location.name}</td>
                <td className="px-6 py-4 text-right font-medium">{item.physical_quantity}</td>
                <td className="px-6 py-4 text-right font-medium text-amber-600">{item.reserved_quantity}</td>
                <td className="px-6 py-4 text-right font-bold text-green-600">{item.available_quantity}</td>
              </tr>
            ))}
            {inventory.length === 0 && (
              <tr>
                <td colSpan={5} className="px-6 py-8 text-center text-gray-500">No inventory records found.</td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
};

export default Inventory;