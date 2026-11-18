import { useEffect, useState } from 'react';
import { api } from '../services/api';
import { CheckCircle, Truck, Clock, Plus } from 'lucide-react';

const Orders = () => {
  const [orders, setOrders] = useState<any[]>([]);
  const [isLoading, setIsLoading] = useState(true);

  const fetchOrders = async () => {
    try {
      const response = await api.get('/orders');
      setOrders(response.data);
    } catch (error) {
      console.error("Failed to fetch orders", error);
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    fetchOrders();
  }, []);

  const handleAction = async (orderId: string, action: 'confirm' | 'dispatch') => {
    try {
      await api.post(`/orders/${orderId}/${action}`);
      fetchOrders(); // Refresh the list to show new status
    } catch (error: any) {
      alert(error.response?.data?.detail || `Failed to ${action} order`);
    }
  };

  const createSampleOrder = async () => {
    try {
      const custRes = await api.get('/customers');
      const invRes = await api.get('/inventory');

      if (custRes.data.length === 0 || invRes.data.length === 0) {
        alert("Missing customer or inventory data to create an order.");
        return;
      }

      const orderData = {
        customer_id: custRes.data[0].id,
        source_location_id: invRes.data[0].location.id,
        items: [
          {
            product_id: invRes.data[0].product.id,
            quantity: 2 // Ordering 2 units of the first available product
          }
        ]
      };

      await api.post('/orders', orderData);
      fetchOrders();
    } catch (error: any) {
      alert(error.response?.data?.detail || "Error creating sample order");
    }
  };

  const getStatusBadge = (status: string) => {
    switch (status) {
      case 'draft': return <span className="inline-flex items-center rounded-full bg-gray-100 px-2.5 py-0.5 text-xs font-medium text-gray-800"><Clock className="mr-1 h-3 w-3" /> Draft</span>;
      case 'confirmed': return <span className="inline-flex items-center rounded-full bg-amber-100 px-2.5 py-0.5 text-xs font-medium text-amber-800"><CheckCircle className="mr-1 h-3 w-3" /> Confirmed</span>;
      case 'dispatched': return <span className="inline-flex items-center rounded-full bg-blue-100 px-2.5 py-0.5 text-xs font-medium text-blue-800"><Truck className="mr-1 h-3 w-3" /> Dispatched</span>;
      default: return <span className="inline-flex items-center rounded-full bg-gray-100 px-2.5 py-0.5 text-xs font-medium text-gray-800">{status}</span>;
    }
  };

  if (isLoading) return <div className="p-4 text-gray-500">Loading orders...</div>;

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold text-gray-900">Order Management</h1>
        <button 
          onClick={createSampleOrder}
          className="flex items-center rounded-md bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700"
        >
          <Plus className="mr-2 h-4 w-4" />
          Create Sample Order
        </button>
      </div>

      <div className="overflow-hidden rounded-lg border border-gray-200 bg-white shadow-sm">
        <table className="w-full text-left text-sm text-gray-500">
          <thead className="bg-gray-50 text-xs uppercase text-gray-700">
            <tr>
              <th className="px-6 py-4 font-medium">Order Number</th>
              <th className="px-6 py-4 font-medium">Customer</th>
              <th className="px-6 py-4 font-medium">Status</th>
              <th className="px-6 py-4 text-right font-medium">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-200">
            {orders.map((order) => (
              <tr key={order.id} className="hover:bg-gray-50">
                <td className="px-6 py-4 font-medium text-gray-900">{order.order_number}</td>
                <td className="px-6 py-4">{order.customer?.name || "Unknown"}</td>
                <td className="px-6 py-4">{getStatusBadge(order.status)}</td>
                <td className="px-6 py-4 text-right">
                  {order.status === 'draft' && (
                    <button onClick={() => handleAction(order.id, 'confirm')} className="text-amber-600 hover:text-amber-900 font-medium">
                      Confirm
                    </button>
                  )}
                  {order.status === 'confirmed' && (
                    <button onClick={() => handleAction(order.id, 'dispatch')} className="text-blue-600 hover:text-blue-900 font-medium">
                      Dispatch
                    </button>
                  )}
                </td>
              </tr>
            ))}
            {orders.length === 0 && (
              <tr>
                <td colSpan={4} className="px-6 py-8 text-center text-gray-500">No orders found. Click the button above to generate one.</td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
};

export default Orders;