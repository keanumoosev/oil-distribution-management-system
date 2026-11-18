import { useEffect, useState } from 'react';
import { api } from '../services/api';
import { MapPin, Phone, CheckCircle } from 'lucide-react';

const CourierApp = () => {
  const [deliveries, setDeliveries] = useState<any[]>([]);
  const [isLoading, setIsLoading] = useState(true);

  const fetchDeliveries = async () => {
    try {
      const response = await api.get('/orders');
      // Couriers only care about dispatched orders
      const active = response.data.filter((o: any) => o.status === 'dispatched');
      setDeliveries(active);
    } catch (error) {
      console.error("Failed to fetch deliveries", error);
    } finally {
      setIsLoading(false);
    }
  };

  useEffect(() => {
    fetchDeliveries();
  }, []);

  const handleDeliver = async (orderId: string) => {
    if (!window.confirm("Mark this order as delivered?")) return;
    
    try {
      await api.post(`/orders/${orderId}/deliver`);
      fetchDeliveries();
    } catch (error: any) {
      alert(error.response?.data?.detail || "Failed to complete delivery");
    }
  };

  if (isLoading) return <div className="text-center p-8 text-gray-500">Loading route...</div>;

  return (
    <div className="space-y-4 pb-8">
      <h2 className="text-xl font-bold text-gray-800 mb-4">Active Route ({deliveries.length})</h2>
      
      {deliveries.length === 0 ? (
        <div className="bg-white p-8 rounded-xl shadow-sm text-center border border-gray-200">
          <CheckCircle className="mx-auto h-12 w-12 text-green-500 mb-3" />
          <p className="text-gray-600 font-medium">No active deliveries!</p>
          <p className="text-sm text-gray-400 mt-1">You're all caught up.</p>
        </div>
      ) : (
        deliveries.map(order => (
          <div key={order.id} className="bg-white rounded-xl shadow-sm border border-gray-200 overflow-hidden">
            <div className="bg-gray-50 p-4 border-b border-gray-200 flex justify-between items-center">
              <span className="font-bold text-gray-900">{order.order_number}</span>
            </div>
            
            <div className="p-4 space-y-3">
              <div className="flex items-start">
                <MapPin className="h-5 w-5 text-gray-400 mr-3 mt-0.5" />
                <div>
                  <p className="font-medium text-gray-900">{order.customer.name}</p>
                  <p className="text-sm text-gray-600">{order.customer.address}</p>
                </div>
              </div>
              
              <div className="flex items-center">
                <Phone className="h-5 w-5 text-gray-400 mr-3" />
                <a href={`tel:${order.customer.phone}`} className="text-blue-600 text-sm font-medium">
                  {order.customer.phone}
                </a>
              </div>
            </div>

            <div className="p-4 bg-gray-50 border-t border-gray-200">
              <button 
                onClick={() => handleDeliver(order.id)}
                className="w-full py-3 bg-green-600 hover:bg-green-700 text-white font-bold rounded-lg shadow-sm transition-colors"
              >
                Mark as Delivered
              </button>
            </div>
          </div>
        ))
      )}
    </div>
  );
};

export default CourierApp;