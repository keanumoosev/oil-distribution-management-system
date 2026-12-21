import { useCallback, useEffect, useState } from 'react';
import { Plus, ShoppingCart } from 'lucide-react';
import { api } from '../services/api';
import { useAuth } from '../context/AuthContext';
import StatusBadge from '../components/StatusBadge';
import EventsModal from '../components/EventsModal';
import OrderForm from '../components/OrderForm';
import OrderDetailsModal from '../components/OrderDetailsModal';
import { money, orderTotal, itemCount } from '../components/money';
import Modal from '../components/Modal';
import Button from '../components/Button';
import Card from '../components/Card';
import { Select, Textarea, FilterSelect } from '../components/Input';
import { Table, THead, Th, Td, TBody } from '../components/Table';
import { PageHeader, LoadingState, EmptyState, ErrorState } from '../components/States';
import { useConfirm, useToast } from '../components/Feedback';
import { errorMessage } from '../components/errors';

const FILTERS = ['all', 'draft', 'confirmed', 'dispatched', 'delivered', 'cancelled'];

const Orders = () => {
  const { user } = useAuth();
  const isAdmin = user?.role === 'admin';
  const confirm = useConfirm();
  const toast = useToast();

  const [orders, setOrders] = useState<any[]>([]);
  const [couriers, setCouriers] = useState<any[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [loadError, setLoadError] = useState('');
  const [filter, setFilter] = useState('all');
  const [courierFilter, setCourierFilter] = useState('');

  const [showForm, setShowForm] = useState(false);
  const [history, setHistory] = useState<any | null>(null);
  const [details, setDetails] = useState<any | null>(null);
  const [loadCheck, setLoadCheck] = useState<{ order: any; note: string } | null>(null);
  const [moving, setMoving] = useState<{ order: any; courierId: string } | null>(null);
  const [busy, setBusy] = useState(false);

  const fetchOrders = useCallback(async () => {
    try {
      const [o, c] = await Promise.all([
        api.get('/orders', { params: courierFilter ? { courier_id: courierFilter } : {} }),
        api.get('/users/couriers'),
      ]);
      setOrders(o.data);
      setCouriers(c.data);
      setLoadError('');
    } catch (error) {
      setLoadError(errorMessage(error, 'Failed to load orders'));
    } finally {
      setIsLoading(false);
    }
  }, [courierFilter]);

  useEffect(() => { fetchOrders(); }, [fetchOrders]);

  const courierName = (id?: string | null) => couriers.find((c) => c.id === id)?.full_name ?? '—';

  const run = async (fn: () => Promise<unknown>, success: string, fallback: string) => {
    setBusy(true);
    try {
      await fn();
      toast.success(success);
      await fetchOrders();
      return true;
    } catch (error) {
      toast.error(errorMessage(error, fallback));
      return false;
    } finally {
      setBusy(false);
    }
  };

  const post = (order: any, action: string, success: string) =>
    run(() => api.post(`/orders/${order.id}/${action}`), success, `Failed to ${action} the order`);

  const dispatch = async (order: any) => {
    if (await confirm({ title: `Dispatch ${order.order_number}?`, message: 'The goods leave the warehouse and stock is reduced.', confirmLabel: 'Dispatch' }))
      post(order, 'dispatch', `${order.order_number} dispatched`);
  };

  const cancel = async (order: any) => {
    if (await confirm({ title: `Cancel ${order.order_number}?`, message: 'The reserved stock is released. This cannot be undone.', confirmLabel: 'Cancel order', danger: true }))
      post(order, 'cancel', `${order.order_number} cancelled`);
  };

  const submitLoadCheck = async () => {
    if (!loadCheck) return;
    const ok = await run(() => api.post(`/orders/${loadCheck.order.id}/check-load`, { note: loadCheck.note.trim() || null }),
      'Load check recorded', 'Failed to record the load check');
    if (ok) setLoadCheck(null);
  };

  const submitMove = async () => {
    if (!moving?.courierId) return;
    const ok = await run(() => api.put(`/orders/${moving.order.id}/courier`, { courier_id: moving.courierId }),
      'Courier changed', 'Failed to change the courier');
    if (ok) setMoving(null);
  };

  const visible = orders.filter((o) => filter === 'all' || o.status === filter);
  const canEditOpen = (o: any) => o.status === 'draft' || o.status === 'confirmed';

  const actions = (order: any) => (
    <div className="flex flex-wrap items-center gap-1">
      {order.status === 'draft' && <Button size="sm" variant="secondary" disabled={busy} onClick={() => post(order, 'confirm', `${order.order_number} confirmed`)}>Confirm</Button>}
      {order.status === 'confirmed' && <Button size="sm" disabled={busy} onClick={() => dispatch(order)}>Dispatch</Button>}
      {(order.status === 'confirmed' || order.status === 'dispatched') && (
        <Button size="sm" variant="secondary" disabled={busy} onClick={() => setLoadCheck({ order, note: '' })}>Load checked</Button>
      )}
      {isAdmin && canEditOpen(order) && <Button size="sm" variant="ghost" onClick={() => setMoving({ order, courierId: '' })}>Change courier</Button>}
      {canEditOpen(order) && <Button size="sm" variant="ghost" className="text-red-700 hover:bg-red-50" disabled={busy} onClick={() => cancel(order)}>Cancel</Button>}
      <Button size="sm" variant="ghost" onClick={() => setDetails(order)}>Details</Button>
      <Button size="sm" variant="ghost" onClick={() => setHistory(order)}>History</Button>
    </div>
  );

  return (
    <div className="space-y-6">
      <PageHeader title="Order Management" subtitle={`${orders.length} order${orders.length === 1 ? '' : 's'}`}
        actions={<Button icon={<Plus className="h-4 w-4" aria-hidden />} onClick={() => setShowForm(true)}>New order</Button>} />

      <div className="grid grid-cols-1 gap-3 sm:flex sm:flex-wrap">
        <FilterSelect label="Filter by status" value={filter} onChange={(e) => setFilter(e.target.value)}>
          {FILTERS.map((f) => <option key={f} value={f}>{f === 'all' ? 'All statuses' : f[0].toUpperCase() + f.slice(1)}</option>)}
        </FilterSelect>
        <FilterSelect label="Filter by courier" value={courierFilter} onChange={(e) => setCourierFilter(e.target.value)}>
          <option value="">All couriers</option>
          {couriers.map((c) => <option key={c.id} value={c.id}>{c.full_name}</option>)}
        </FilterSelect>
      </div>

      {isLoading ? <LoadingState label="Loading orders..." /> : loadError ? <ErrorState message={loadError} onRetry={fetchOrders} /> : visible.length === 0 ? (
        <Card><EmptyState icon={<ShoppingCart className="h-6 w-6" aria-hidden />} title="No orders found"
          text={filter === 'all' && !courierFilter ? 'Create the first order with the New order button.' : 'Try another filter.'} /></Card>
      ) : (
        <>
          {/* Phone: one card per order */}
          <ul className="space-y-3 md:hidden">
            {visible.map((order) => (
              <li key={order.id}><Card className="space-y-3">
                <div className="flex items-start justify-between gap-2">
                  <div className="min-w-0">
                    <p className="font-bold text-gray-900">{order.order_number}</p>
                    <p className="truncate text-sm text-gray-700">{order.customer?.name || 'Unknown'}</p>
                    <p className="text-xs text-gray-600">Courier: {courierName(order.courier_id)}</p>
                  </div>
                  <StatusBadge status={order.status} />
                </div>
                <button type="button" onClick={() => setDetails(order)} className="block w-full rounded-lg bg-gray-50 p-2 text-left text-sm text-gray-800 hover:bg-gray-100">
                  <span className="block truncate">{order.items.map((i: any) => `${i.quantity} × ${i.product.name}`).join(', ')}</span>
                  <span className="font-bold text-gray-900">{money(orderTotal(order))}</span>
                </button>
                {actions(order)}
              </Card></li>
            ))}
          </ul>

          {/* Laptop: table */}
          <div className="hidden md:block">
            <Table>
              <THead><Th>Order Number</Th><Th>Customer</Th><Th>Items</Th><Th align="right">Total</Th><Th>Courier</Th><Th>Status</Th><Th>Actions</Th></THead>
              <TBody>
                {visible.map((order) => (
                  <tr key={order.id} className="hover:bg-gray-50">
                    <Td className="font-semibold text-gray-900">
                      <button type="button" onClick={() => setDetails(order)} className="underline decoration-dotted underline-offset-2 hover:text-blue-700">{order.order_number}</button>
                    </Td>
                    <Td>{order.customer?.name || 'Unknown'}</Td>
                    <Td>
                      <span className="block max-w-56 truncate" title={order.items.map((i: any) => `${i.quantity} × ${i.product.name}`).join(', ')}>
                        {order.items.map((i: any) => `${i.quantity} × ${i.product.name}`).join(', ')}
                      </span>
                      <span className="text-xs text-gray-600">{itemCount(order)} units</span>
                    </Td>
                    <Td align="right" className="font-semibold text-gray-900">{money(orderTotal(order))}</Td>
                    <Td>{courierName(order.courier_id)}</Td>
                    <Td><StatusBadge status={order.status} /></Td>
                    <Td>{actions(order)}</Td>
                  </tr>
                ))}
              </TBody>
            </Table>
          </div>
        </>
      )}

      {showForm && (
        <Modal title="New order" size="lg" onClose={() => setShowForm(false)}>
          <OrderForm onCreated={() => { setShowForm(false); toast.success('Order created'); fetchOrders(); }} onCancel={() => setShowForm(false)} />
        </Modal>
      )}

      {details && (
        <OrderDetailsModal order={details} courierName={courierName(details.courier_id)} onClose={() => setDetails(null)}
          onHistory={() => { setHistory(details); setDetails(null); }} />
      )}

      {history && <EventsModal orderId={history.id} orderNumber={history.order_number} onClose={() => setHistory(null)} />}

      {loadCheck && (
        <Modal title={`Load checked: ${loadCheck.order.order_number}`} onClose={() => setLoadCheck(null)}
          footer={<>
            <Button variant="secondary" onClick={() => setLoadCheck(null)}>Cancel</Button>
            <Button loading={busy} onClick={submitLoadCheck}>Record load check</Button>
          </>}>
          <Textarea label="Note from the warehouse clipboard (optional)" maxLength={200} value={loadCheck.note}
            onChange={(e) => setLoadCheck({ ...loadCheck, note: e.target.value })} />
        </Modal>
      )}

      {moving && (
        <Modal title={`Change courier: ${moving.order.order_number}`} onClose={() => setMoving(null)}
          footer={<>
            <Button variant="secondary" onClick={() => setMoving(null)}>Cancel</Button>
            <Button loading={busy} disabled={!moving.courierId} onClick={submitMove}>Move order</Button>
          </>}>
          <Select label="New courier" value={moving.courierId} onChange={(e) => setMoving({ ...moving, courierId: e.target.value })}>
            <option value="">Choose...</option>
            {couriers.filter((c) => c.id !== moving.order.courier_id).map((c) => <option key={c.id} value={c.id}>{c.full_name}</option>)}
          </Select>
        </Modal>
      )}
    </div>
  );
};

export default Orders;
