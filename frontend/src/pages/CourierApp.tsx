import { useCallback, useEffect, useState } from 'react';
import { MapPin, Phone, CheckCircle, History, Truck, ClipboardList, ArrowLeftRight, PlusCircle } from 'lucide-react';
import { api } from '../services/api';
import { useAuth } from '../context/AuthContext';
import StatusBadge from '../components/StatusBadge';
import EventsModal from '../components/EventsModal';
import OrderForm from '../components/OrderForm';
import OrderDetailsModal from '../components/OrderDetailsModal';
import { money, orderTotal } from '../components/money';
import Modal from '../components/Modal';
import Button from '../components/Button';
import Card from '../components/Card';
import { Input, Select } from '../components/Input';
import { LoadingState, EmptyState, ErrorState } from '../components/States';
import { useConfirm, useToast } from '../components/Feedback';
import { errorMessage } from '../components/errors';

type Tab = 'route' | 'orders' | 'handovers' | 'new';

const itemsText = (order: any) => order.items.map((i: any) => `${i.quantity} × ${i.product.name}`).join(', ');

const CourierApp = () => {
  const { user } = useAuth();
  const confirm = useConfirm();
  const toast = useToast();
  const [tab, setTab] = useState<Tab>('route');
  const [orders, setOrders] = useState<any[]>([]);
  const [handovers, setHandovers] = useState<any[]>([]);
  const [couriers, setCouriers] = useState<any[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [loadError, setLoadError] = useState('');
  const [history, setHistory] = useState<any | null>(null);
  const [details, setDetails] = useState<any | null>(null);
  const [offer, setOffer] = useState<{ order: any; to: string; note: string } | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      const [o, h, c] = await Promise.all([api.get('/orders'), api.get('/orders/handovers'), api.get('/users/couriers')]);
      setOrders(o.data);
      setHandovers(h.data);
      setCouriers(c.data.filter((x: any) => x.id !== user?.id));
      setLoadError('');
    } catch (error) {
      setLoadError(errorMessage(error, 'Failed to load your orders'));
    } finally {
      setIsLoading(false);
    }
  }, [user?.id]);

  useEffect(() => { load(); }, [load]);

  const run = async (call: () => Promise<unknown>, success: string, fallback: string) => {
    setBusy(true);
    try {
      await call();
      toast.success(success);
      await load();
      return true;
    } catch (error) {
      toast.error(errorMessage(error, fallback));
      return false;
    } finally {
      setBusy(false);
    }
  };

  const post = (path: string, success: string, fallback: string) => run(() => api.post(path), success, fallback);

  const ask = async (title: string, message: string, label: string, danger = false) =>
    confirm({ title, message, confirmLabel: label, danger });

  const sendOffer = async () => {
    if (!offer) return;
    const ok = await run(() => api.post(`/orders/${offer.order.id}/handover`, { to_courier_id: offer.to || null, note: offer.note.trim() || null }),
      'Order offered', 'Failed to offer the order');
    if (ok) setOffer(null);
  };

  const dispatched = orders.filter((o) => o.status === 'dispatched');
  const open = orders.filter((o) => o.status === 'draft' || o.status === 'confirmed');
  const offeredIds = new Set(handovers.filter((h) => h.from_courier_id === user?.id).map((h) => h.order_id));
  const incoming = handovers.filter((h) => h.from_courier_id !== user?.id);
  const outgoing = handovers.filter((h) => h.from_courier_id === user?.id);

  const tabs: { id: Tab; label: string; icon: any; badge?: number }[] = [
    { id: 'route', label: 'Route', icon: Truck, badge: dispatched.length },
    { id: 'orders', label: 'Orders', icon: ClipboardList, badge: open.length },
    { id: 'handovers', label: 'Handovers', icon: ArrowLeftRight, badge: incoming.length },
    { id: 'new', label: 'New', icon: PlusCircle },
  ];

  if (isLoading) return <LoadingState label="Loading..." />;
  if (loadError) return <ErrorState message={loadError} onRetry={load} />;

  return (
    <div className="space-y-4">
      {tab === 'route' && (
        dispatched.length === 0 ? (
          <Card><EmptyState icon={<CheckCircle className="h-8 w-8 text-green-600" aria-hidden />} title="No active deliveries!" text="Loaded orders appear here." /></Card>
        ) : dispatched.map((order) => (
          <Card key={order.id} padded={false} className="overflow-hidden">
            <div className="flex items-center justify-between border-b border-gray-200 bg-gray-50 px-4 py-3">
              <span className="font-bold text-gray-900">{order.order_number}</span>
              <button onClick={() => setHistory(order)} aria-label={`History of ${order.order_number}`}
                className="flex h-11 w-11 items-center justify-center rounded-lg text-gray-600 hover:bg-gray-200"><History className="h-5 w-5" aria-hidden /></button>
            </div>
            <div className="space-y-3 p-4">
              <div className="flex items-start gap-3">
                <MapPin className="mt-0.5 h-5 w-5 shrink-0 text-gray-500" aria-hidden />
                <div>
                  <p className="font-semibold text-gray-900">{order.customer.name}</p>
                  <p className="text-sm text-gray-700">{order.customer.address}</p>
                </div>
              </div>
              <a href={`tel:${order.customer.phone}`} className="flex min-h-11 items-center gap-3 text-base font-semibold text-blue-700">
                <Phone className="h-5 w-5 shrink-0" aria-hidden /> {order.customer.phone}
              </a>
              <button type="button" onClick={() => setDetails(order)} className="block w-full rounded-lg bg-gray-50 p-3 text-left text-sm text-gray-800 active:bg-gray-100">
                <span className="block">{itemsText(order)}</span>
                <span className="mt-1 block font-bold text-gray-900">{money(orderTotal(order))} · tap for details</span>
              </button>
            </div>
            <div className="border-t border-gray-200 bg-gray-50 p-4">
              <Button variant="success" size="lg" block disabled={busy}
                onClick={async () => { if (await ask(`Deliver ${order.order_number}?`, `Mark the order for ${order.customer.name} as delivered.`, 'Mark delivered')) post(`/orders/${order.id}/deliver`, 'Delivered', 'Failed to complete delivery'); }}>
                Mark as Delivered
              </Button>
            </div>
          </Card>
        ))
      )}

      {tab === 'orders' && (
        open.length === 0 ? (
          <Card><EmptyState title="No open orders" text="Use the New tab to write one." action={<Button onClick={() => setTab('new')}>New order</Button>} /></Card>
        ) : open.map((order) => (
          <Card key={order.id} className="space-y-3">
            <div className="flex items-center justify-between gap-2">
              <span className="font-bold text-gray-900">{order.order_number}</span>
              <div className="flex items-center gap-1">
                <StatusBadge status={order.status} />
                <button onClick={() => setHistory(order)} aria-label={`History of ${order.order_number}`}
                  className="flex h-11 w-11 items-center justify-center rounded-lg text-gray-600 hover:bg-gray-100"><History className="h-5 w-5" aria-hidden /></button>
              </div>
            </div>
            <div>
              <p className="font-semibold text-gray-900">{order.customer.name}</p>
              <button type="button" onClick={() => setDetails(order)} className="mt-1 block w-full rounded-lg bg-gray-50 p-3 text-left text-sm text-gray-800 active:bg-gray-100">
                <span className="block">{itemsText(order)}</span>
                <span className="mt-1 block font-bold text-gray-900">{money(orderTotal(order))} · tap for details</span>
              </button>
            </div>

            {offeredIds.has(order.id) ? (
              <p className="rounded-lg bg-amber-50 p-3 text-sm font-medium text-amber-900">Offered to another courier. Waiting for an answer (see Handovers).</p>
            ) : (
              <div className="grid grid-cols-2 gap-2">
                {order.status === 'draft' && (
                  <Button size="lg" disabled={busy} className="col-span-2" onClick={() => post(`/orders/${order.id}/confirm`, 'Order confirmed', 'Failed to confirm')}>Confirm</Button>
                )}
                {order.status === 'confirmed' && (
                  <Button size="lg" disabled={busy} className="col-span-2"
                    onClick={async () => { if (await ask(`Mark ${order.order_number} as loaded?`, 'The goods leave the warehouse stock.', 'I loaded it')) post(`/orders/${order.id}/dispatch`, 'Marked as loaded', 'Failed to dispatch'); }}>
                    I loaded it
                  </Button>
                )}
                <Button size="lg" variant="secondary" onClick={() => setOffer({ order, to: '', note: '' })}>Hand over</Button>
                <Button size="lg" variant="secondary" className="text-red-700" disabled={busy}
                  onClick={async () => { if (await ask(`Cancel ${order.order_number}?`, 'The reserved stock is released.', 'Cancel order', true)) post(`/orders/${order.id}/cancel`, 'Order cancelled', 'Failed to cancel'); }}>
                  Cancel
                </Button>
              </div>
            )}
          </Card>
        ))
      )}

      {tab === 'handovers' && (
        <div className="space-y-4">
          <h2 className="text-sm font-bold uppercase tracking-wide text-gray-700">Offered to you</h2>
          {incoming.length === 0 && <Card><p className="text-sm text-gray-600">Nothing offered to you.</p></Card>}
          {incoming.map((h) => (
            <Card key={h.id} className="space-y-2">
              <p className="font-bold text-gray-900">{h.order.order_number} · {h.order.customer.name}</p>
              <p className="text-sm text-gray-700">{itemsText(h.order)}</p>
              <p className="text-sm font-bold text-gray-900">{money(orderTotal(h.order))}</p>
              {h.note && <p className="text-sm text-gray-700">“{h.note}”</p>}
              <div className="grid grid-cols-2 gap-2 pt-1">
                <Button size="lg" variant="success" disabled={busy} onClick={() => post(`/orders/handovers/${h.id}/accept`, 'Order accepted', 'Failed to accept')}>Accept</Button>
                <Button size="lg" variant="secondary" disabled={busy} onClick={() => post(`/orders/handovers/${h.id}/decline`, 'Offer declined', 'Failed to decline')}>Decline</Button>
              </div>
            </Card>
          ))}

          <h2 className="pt-2 text-sm font-bold uppercase tracking-wide text-gray-700">You offered</h2>
          {outgoing.length === 0 && <Card><p className="text-sm text-gray-600">No pending offers.</p></Card>}
          {outgoing.map((h) => (
            <Card key={h.id} className="flex items-center justify-between gap-3">
              <div className="min-w-0">
                <p className="font-bold text-gray-900">{h.order.order_number}</p>
                <p className="text-sm text-gray-700">{h.to_courier_id ? (couriers.find((c) => c.id === h.to_courier_id)?.full_name ?? 'A courier') : 'Any courier'}</p>
              </div>
              <Button size="lg" variant="secondary" disabled={busy} onClick={() => post(`/orders/handovers/${h.id}/withdraw`, 'Offer withdrawn', 'Failed to withdraw')}>Withdraw</Button>
            </Card>
          ))}
        </div>
      )}

      {tab === 'new' && (
        <Card>
          <h2 className="mb-4 text-lg font-bold text-gray-900">New order</h2>
          <OrderForm onCreated={async () => { toast.success('Order created'); await load(); setTab('orders'); }} />
        </Card>
      )}

      {/* Bottom tab bar: reachable with the thumb */}
      <nav aria-label="Courier sections" className="fixed inset-x-0 bottom-0 z-30 border-t border-gray-200 bg-white pb-[env(safe-area-inset-bottom)] shadow-[0_-2px_8px_rgba(0,0,0,0.06)]">
        <div className="mx-auto grid max-w-md grid-cols-4">
          {tabs.map((t) => (
            <button key={t.id} onClick={() => setTab(t.id)} aria-current={tab === t.id ? 'page' : undefined}
              className={`relative flex min-h-16 flex-col items-center justify-center gap-1 text-xs font-semibold focus-visible:outline-2 focus-visible:-outline-offset-2 ${tab === t.id ? 'text-blue-800' : 'text-gray-600'}`}>
              <t.icon className="h-6 w-6" aria-hidden />
              {t.label}
              {tab === t.id && <span className="absolute inset-x-4 top-0 h-0.5 rounded-full bg-blue-700" aria-hidden />}
              {!!t.badge && <span className="absolute right-4 top-2 min-w-5 rounded-full bg-red-600 px-1.5 text-center text-[11px] font-bold leading-5 text-white" aria-label={`${t.badge} waiting`}>{t.badge}</span>}
            </button>
          ))}
        </div>
      </nav>

      {details && (
        <OrderDetailsModal order={details} onClose={() => setDetails(null)} onHistory={() => { setHistory(details); setDetails(null); }} />
      )}

      {history && <EventsModal orderId={history.id} orderNumber={history.order_number} onClose={() => setHistory(null)} />}

      {offer && (
        <Modal title={`Hand over ${offer.order.order_number}`} onClose={() => setOffer(null)}
          footer={<>
            <Button variant="secondary" size="lg" onClick={() => setOffer(null)}>Cancel</Button>
            <Button size="lg" loading={busy} onClick={sendOffer}>Offer this order</Button>
          </>}>
          <div className="space-y-4">
            <Select label="Offer to" value={offer.to} onChange={(e) => setOffer({ ...offer, to: e.target.value })}>
              <option value="">Any courier can accept</option>
              {couriers.map((c) => <option key={c.id} value={c.id}>{c.full_name}</option>)}
            </Select>
            <Input label="Note (optional)" maxLength={200} value={offer.note} onChange={(e) => setOffer({ ...offer, note: e.target.value })} />
          </div>
        </Modal>
      )}
    </div>
  );
};

export default CourierApp;
