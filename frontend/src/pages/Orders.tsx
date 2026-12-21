import { useCallback, useEffect, useState } from 'react';
import { Plus } from 'lucide-react';
import { api } from '../services/api';
import { useAuth } from '../context/AuthContext';
import StatusBadge from '../components/StatusBadge';
import EventsModal from '../components/EventsModal';
import OrderForm from '../components/OrderForm';
import { errorMessage } from '../components/errors';

const FILTERS = ['all', 'draft', 'confirmed', 'dispatched', 'delivered', 'cancelled'];

const Orders = () => {
  const { user } = useAuth();
  const isAdmin = user?.role === 'admin';
  const [orders, setOrders] = useState<any[]>([]);
  const [couriers, setCouriers] = useState<any[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [showForm, setShowForm] = useState(false);
  const [history, setHistory] = useState<any | null>(null);
  const [filter, setFilter] = useState('all');
  const [courierFilter, setCourierFilter] = useState('');

  const fetchOrders = useCallback(async () => {
    try {
      const [o, c] = await Promise.all([
        api.get('/orders', { params: courierFilter ? { courier_id: courierFilter } : {} }),
        api.get('/users/couriers'),
      ]);
      setOrders(o.data);
      setCouriers(c.data);
    } catch (error) {
      console.error('Failed to fetch orders', error);
    } finally {
      setIsLoading(false);
    }
  }, [courierFilter]);

  useEffect(() => { fetchOrders(); }, [fetchOrders]);

  const courierName = (id?: string | null) => couriers.find((c) => c.id === id)?.full_name ?? '—';

  const call = async (fn: () => Promise<unknown>, fallback: string) => {
    try {
      await fn();
      await fetchOrders();
    } catch (error: any) {
      alert(errorMessage(error, fallback));
    }
  };

  const act = (id: string, action: string, confirmText?: string) => {
    if (confirmText && !window.confirm(confirmText)) return;
    call(() => api.post(`/orders/${id}/${action}`), `Failed to ${action} order`);
  };

  const checkLoad = (id: string) => {
    const note = window.prompt('Note from the warehouse clipboard (optional):');
    if (note === null) return; // pressed Cancel
    call(() => api.post(`/orders/${id}/check-load`, { note: note.trim() || null }), 'Failed to record the load check');
  };

  const changeCourier = (order: any) => {
    const list = couriers.map((c, i) => `${i + 1}. ${c.full_name}`).join('\n');
    const answer = window.prompt(`Move ${order.order_number} to which courier? Type the number:\n${list}`);
    if (!answer) return;
    const chosen = couriers[parseInt(answer, 10) - 1];
    if (!chosen) return alert('That number is not in the list.');
    call(() => api.put(`/orders/${order.id}/courier`, { courier_id: chosen.id }), 'Failed to change the courier');
  };

  const link = 'font-medium hover:underline';
  const visible = orders.filter((o) => filter === 'all' || o.status === filter);

  if (isLoading) return <div className="p-4 text-gray-500">Loading orders...</div>;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-2xl font-bold text-gray-900">Order Management</h1>
        <button onClick={() => setShowForm((v) => !v)}
          className="flex items-center rounded-md bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700">
          <Plus className="mr-2 h-4 w-4" /> New order
        </button>
      </div>

      {showForm && (
        <div className="max-w-xl">
          <OrderForm onCreated={() => { setShowForm(false); fetchOrders(); }} onCancel={() => setShowForm(false)} />
        </div>
      )}

      <div className="flex flex-wrap gap-3">
        <select className="rounded-md border border-gray-300 bg-white px-3 py-2 text-sm" value={filter} onChange={(e) => setFilter(e.target.value)}>
          {FILTERS.map((f) => <option key={f} value={f}>{f === 'all' ? 'All statuses' : f}</option>)}
        </select>
        <select className="rounded-md border border-gray-300 bg-white px-3 py-2 text-sm" value={courierFilter} onChange={(e) => setCourierFilter(e.target.value)}>
          <option value="">All couriers</option>
          {couriers.map((c) => <option key={c.id} value={c.id}>{c.full_name}</option>)}
        </select>
      </div>

      <div className="overflow-x-auto rounded-lg border border-gray-200 bg-white shadow-sm">
        <table className="w-full text-left text-sm text-gray-500">
          <thead className="bg-gray-50 text-xs uppercase text-gray-700">
            <tr>
              <th className="px-6 py-4 font-medium">Order Number</th>
              <th className="px-6 py-4 font-medium">Customer</th>
              <th className="px-6 py-4 font-medium">Courier</th>
              <th className="px-6 py-4 font-medium">Status</th>
              <th className="px-6 py-4 text-right font-medium">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-200">
            {visible.map((order) => (
              <tr key={order.id} className="hover:bg-gray-50">
                <td className="px-6 py-4 font-medium text-gray-900">{order.order_number}</td>
                <td className="px-6 py-4">{order.customer?.name || 'Unknown'}</td>
                <td className="px-6 py-4">{courierName(order.courier_id)}</td>
                <td className="px-6 py-4"><StatusBadge status={order.status} /></td>
                <td className="space-x-3 px-6 py-4 text-right">
                  {order.status === 'draft' && <button onClick={() => act(order.id, 'confirm')} className={`${link} text-amber-600`}>Confirm</button>}
                  {order.status === 'confirmed' && <button onClick={() => act(order.id, 'dispatch', 'Dispatch this order? Stock leaves the warehouse.')} className={`${link} text-blue-600`}>Dispatch</button>}
                  {(order.status === 'confirmed' || order.status === 'dispatched') && (
                    <button onClick={() => checkLoad(order.id)} className={`${link} text-green-700`}>Load checked</button>
                  )}
                  {isAdmin && (order.status === 'draft' || order.status === 'confirmed') && (
                    <button onClick={() => changeCourier(order)} className={`${link} text-gray-700`}>Change courier</button>
                  )}
                  {(order.status === 'draft' || order.status === 'confirmed') && (
                    <button onClick={() => act(order.id, 'cancel', 'Cancel this order?')} className={`${link} text-red-600`}>Cancel</button>
                  )}
                  <button onClick={() => setHistory(order)} className={`${link} text-gray-500`}>History</button>
                </td>
              </tr>
            ))}
            {visible.length === 0 && (
              <tr><td colSpan={5} className="px-6 py-8 text-center text-gray-500">No orders found.</td></tr>
            )}
          </tbody>
        </table>
      </div>

      {history && <EventsModal orderId={history.id} orderNumber={history.order_number} onClose={() => setHistory(null)} />}
    </div>
  );
};

export default Orders;
