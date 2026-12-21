import { useCallback, useEffect, useState } from 'react';
import { MapPin, Phone, CheckCircle, History } from 'lucide-react';
import { api } from '../services/api';
import { useAuth } from '../context/AuthContext';
import StatusBadge from '../components/StatusBadge';
import EventsModal from '../components/EventsModal';
import OrderForm from '../components/OrderForm';
import { errorMessage } from '../components/errors';

type Tab = 'route' | 'orders' | 'handovers' | 'new';

const itemsText = (order: any) =>
  order.items.map((i: any) => `${i.quantity} × ${i.product.name}`).join(', ');

const CourierApp = () => {
  const { user } = useAuth();
  const [tab, setTab] = useState<Tab>('route');
  const [orders, setOrders] = useState<any[]>([]);
  const [handovers, setHandovers] = useState<any[]>([]);
  const [couriers, setCouriers] = useState<any[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [history, setHistory] = useState<any | null>(null);
  const [offering, setOffering] = useState<string | null>(null); // order id with the handover panel open
  const [offerTo, setOfferTo] = useState('');
  const [offerNote, setOfferNote] = useState('');

  const load = useCallback(async () => {
    try {
      const [o, h, c] = await Promise.all([api.get('/orders'), api.get('/orders/handovers'), api.get('/users/couriers')]);
      setOrders(o.data);
      setHandovers(h.data);
      setCouriers(c.data.filter((x: any) => x.id !== user?.id));
    } catch (error) {
      console.error('Failed to load', error);
    } finally {
      setIsLoading(false);
    }
  }, [user?.id]);

  useEffect(() => { load(); }, [load]);

  // Runs one API call, shows the server's error message if it fails, then reloads.
  const run = async (call: () => Promise<unknown>, fallback: string) => {
    try {
      await call();
      await load();
    } catch (error: any) {
      alert(errorMessage(error, fallback));
    }
  };

  const post = (path: string, fallback: string, confirmText?: string) => {
    if (confirmText && !window.confirm(confirmText)) return;
    run(() => api.post(path), fallback);
  };

  const sendOffer = async (orderId: string) => {
    await run(
      () => api.post(`/orders/${orderId}/handover`, { to_courier_id: offerTo || null, note: offerNote.trim() || null }),
      'Failed to offer the order',
    );
    setOffering(null); setOfferTo(''); setOfferNote('');
  };

  const dispatched = orders.filter((o) => o.status === 'dispatched');
  const open = orders.filter((o) => o.status === 'draft' || o.status === 'confirmed');
  const offeredIds = new Set(handovers.filter((h) => h.from_courier_id === user?.id).map((h) => h.order_id));
  const incoming = handovers.filter((h) => h.from_courier_id !== user?.id);
  const outgoing = handovers.filter((h) => h.from_courier_id === user?.id);

  const btn = 'rounded-lg px-3 py-2 text-sm font-semibold';

  const tabs: { id: Tab; label: string; badge?: number }[] = [
    { id: 'route', label: 'Route', badge: dispatched.length },
    { id: 'orders', label: 'Orders', badge: open.length },
    { id: 'handovers', label: 'Handovers', badge: incoming.length },
    { id: 'new', label: 'New' },
  ];

  if (isLoading) return <div className="p-8 text-center text-gray-500">Loading...</div>;

  return (
    <div className="space-y-4 pb-8">
      <nav className="grid grid-cols-4 gap-1 rounded-xl bg-gray-200 p-1">
        {tabs.map((t) => (
          <button key={t.id} onClick={() => setTab(t.id)}
            className={`rounded-lg py-2 text-xs font-semibold ${tab === t.id ? 'bg-white text-blue-700 shadow-sm' : 'text-gray-600'}`}>
            {t.label}{t.badge ? ` (${t.badge})` : ''}
          </button>
        ))}
      </nav>

      {tab === 'route' && (
        dispatched.length === 0 ? (
          <div className="rounded-xl border border-gray-200 bg-white p-8 text-center shadow-sm">
            <CheckCircle className="mx-auto mb-3 h-12 w-12 text-green-500" />
            <p className="font-medium text-gray-600">No active deliveries!</p>
            <p className="mt-1 text-sm text-gray-400">Loaded orders appear here.</p>
          </div>
        ) : dispatched.map((order) => (
          <div key={order.id} className="overflow-hidden rounded-xl border border-gray-200 bg-white shadow-sm">
            <div className="flex items-center justify-between border-b border-gray-200 bg-gray-50 p-4">
              <span className="font-bold text-gray-900">{order.order_number}</span>
              <button onClick={() => setHistory(order)} aria-label="History"><History className="h-5 w-5 text-gray-400" /></button>
            </div>
            <div className="space-y-3 p-4">
              <div className="flex items-start">
                <MapPin className="mr-3 mt-0.5 h-5 w-5 text-gray-400" />
                <div>
                  <p className="font-medium text-gray-900">{order.customer.name}</p>
                  <p className="text-sm text-gray-600">{order.customer.address}</p>
                </div>
              </div>
              <div className="flex items-center">
                <Phone className="mr-3 h-5 w-5 text-gray-400" />
                <a href={`tel:${order.customer.phone}`} className="text-sm font-medium text-blue-600">{order.customer.phone}</a>
              </div>
              <p className="text-sm text-gray-500">{itemsText(order)}</p>
            </div>
            <div className="border-t border-gray-200 bg-gray-50 p-4">
              <button onClick={() => post(`/orders/${order.id}/deliver`, 'Failed to complete delivery', 'Mark this order as delivered?')}
                className="w-full rounded-lg bg-green-600 py-3 font-bold text-white shadow-sm hover:bg-green-700">
                Mark as Delivered
              </button>
            </div>
          </div>
        ))
      )}

      {tab === 'orders' && (
        open.length === 0 ? (
          <p className="rounded-xl bg-white p-6 text-center text-sm text-gray-500 shadow-sm">No open orders. Use the New tab to write one.</p>
        ) : open.map((order) => (
          <div key={order.id} className="space-y-3 rounded-xl border border-gray-200 bg-white p-4 shadow-sm">
            <div className="flex items-center justify-between">
              <span className="font-bold text-gray-900">{order.order_number}</span>
              <div className="flex items-center gap-2">
                <StatusBadge status={order.status} />
                <button onClick={() => setHistory(order)} aria-label="History"><History className="h-5 w-5 text-gray-400" /></button>
              </div>
            </div>
            <div>
              <p className="font-medium text-gray-900">{order.customer.name}</p>
              <p className="text-sm text-gray-500">{itemsText(order)}</p>
            </div>

            {offeredIds.has(order.id) ? (
              <p className="rounded-md bg-amber-50 p-2 text-sm text-amber-800">Offered to another courier. Waiting for an answer (see Handovers).</p>
            ) : (
              <div className="flex flex-wrap gap-2">
                {order.status === 'draft' && (
                  <button className={`${btn} bg-amber-500 text-white`} onClick={() => post(`/orders/${order.id}/confirm`, 'Failed to confirm')}>Confirm</button>
                )}
                {order.status === 'confirmed' && (
                  <button className={`${btn} bg-blue-600 text-white`}
                    onClick={() => post(`/orders/${order.id}/dispatch`, 'Failed to dispatch', 'Mark as loaded? The goods leave the warehouse stock.')}>
                    I loaded it
                  </button>
                )}
                <button className={`${btn} border border-gray-300 text-gray-700`} onClick={() => setOffering(offering === order.id ? null : order.id)}>
                  Hand over
                </button>
                <button className={`${btn} text-red-600`} onClick={() => post(`/orders/${order.id}/cancel`, 'Failed to cancel', 'Cancel this order?')}>Cancel</button>
              </div>
            )}

            {offering === order.id && (
              <div className="space-y-2 rounded-lg bg-gray-50 p-3">
                <select className="w-full rounded-md border border-gray-300 bg-white px-3 py-2 text-sm" value={offerTo} onChange={(e) => setOfferTo(e.target.value)}>
                  <option value="">Any courier can accept</option>
                  {couriers.map((c) => <option key={c.id} value={c.id}>{c.full_name}</option>)}
                </select>
                <input className="w-full rounded-md border border-gray-300 px-3 py-2 text-sm" placeholder="Note (optional)" maxLength={200}
                  value={offerNote} onChange={(e) => setOfferNote(e.target.value)} />
                <button className={`${btn} w-full bg-blue-600 text-white`} onClick={() => sendOffer(order.id)}>Offer this order</button>
              </div>
            )}
          </div>
        ))
      )}

      {tab === 'handovers' && (
        <div className="space-y-3">
          <h3 className="text-sm font-bold uppercase text-gray-500">Offered to you</h3>
          {incoming.length === 0 && <p className="rounded-xl bg-white p-4 text-sm text-gray-500 shadow-sm">Nothing offered to you.</p>}
          {incoming.map((h) => (
            <div key={h.id} className="space-y-2 rounded-xl border border-gray-200 bg-white p-4 shadow-sm">
              <p className="font-bold text-gray-900">{h.order.order_number} · {h.order.customer.name}</p>
              <p className="text-sm text-gray-500">{itemsText(h.order)}</p>
              {h.note && <p className="text-sm text-gray-700">“{h.note}”</p>}
              <div className="flex gap-2">
                <button className={`${btn} flex-1 bg-green-600 text-white`} onClick={() => post(`/orders/handovers/${h.id}/accept`, 'Failed to accept')}>Accept</button>
                <button className={`${btn} flex-1 border border-gray-300 text-gray-700`} onClick={() => post(`/orders/handovers/${h.id}/decline`, 'Failed to decline')}>Decline</button>
              </div>
            </div>
          ))}

          <h3 className="pt-2 text-sm font-bold uppercase text-gray-500">You offered</h3>
          {outgoing.length === 0 && <p className="rounded-xl bg-white p-4 text-sm text-gray-500 shadow-sm">No pending offers.</p>}
          {outgoing.map((h) => (
            <div key={h.id} className="flex items-center justify-between rounded-xl border border-gray-200 bg-white p-4 shadow-sm">
              <div>
                <p className="font-bold text-gray-900">{h.order.order_number}</p>
                <p className="text-sm text-gray-500">{h.to_courier_id ? (couriers.find((c) => c.id === h.to_courier_id)?.full_name ?? 'A courier') : 'Any courier'}</p>
              </div>
              <button className={`${btn} border border-gray-300 text-gray-700`} onClick={() => post(`/orders/handovers/${h.id}/withdraw`, 'Failed to withdraw')}>Withdraw</button>
            </div>
          ))}
        </div>
      )}

      {tab === 'new' && <OrderForm onCreated={async () => { await load(); setTab('orders'); }} />}

      {history && <EventsModal orderId={history.id} orderNumber={history.order_number} onClose={() => setHistory(null)} />}
    </div>
  );
};

export default CourierApp;
