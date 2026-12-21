import { useEffect, useMemo, useState } from 'react';
import { Plus, Trash2 } from 'lucide-react';
import { api } from '../services/api';
import { errorMessage } from './errors';

interface Line { product_id: string; quantity: string; }
interface Props { onCreated: () => void; onCancel?: () => void; }

// Creates a draft order. The backend gives the order to the customer's courier,
// and a courier only sees their own customers, so no courier field is needed here.
const OrderForm = ({ onCreated, onCancel }: Props) => {
  const [customers, setCustomers] = useState<any[]>([]);
  const [inventory, setInventory] = useState<any[]>([]);
  const [customerId, setCustomerId] = useState('');
  const [locationId, setLocationId] = useState('');
  const [lines, setLines] = useState<Line[]>([{ product_id: '', quantity: '1' }]);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    Promise.all([api.get('/customers'), api.get('/inventory')])
      .then(([c, i]) => {
        setCustomers(c.data);
        setInventory(i.data);
        if (c.data.length === 1) setCustomerId(c.data[0].id);
      })
      .catch((e) => setError(errorMessage(e, 'Failed to load customers and stock')));
  }, []);

  const locations = useMemo(() => {
    const seen = new Map<string, any>();
    inventory.forEach((row) => seen.set(row.location.id, row.location));
    return [...seen.values()];
  }, [inventory]);

  useEffect(() => {
    if (!locationId && locations.length === 1) setLocationId(locations[0].id);
  }, [locations, locationId]);

  const stockHere = useMemo(
    () => inventory.filter((row) => row.location.id === locationId),
    [inventory, locationId],
  );

  const setLine = (index: number, patch: Partial<Line>) =>
    setLines((prev) => prev.map((l, i) => (i === index ? { ...l, ...patch } : l)));

  const submit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError('');
    const items = lines.map((l) => ({ product_id: l.product_id, quantity: parseInt(l.quantity, 10) }));
    if (!customerId || !locationId) return setError('Choose a customer and a warehouse.');
    if (items.some((i) => !i.product_id || !Number.isInteger(i.quantity) || i.quantity < 1)) {
      return setError('Every line needs a product and a quantity of at least 1.');
    }
    setSaving(true);
    try {
      await api.post('/orders', { customer_id: customerId, source_location_id: locationId, items });
      onCreated();
    } catch (err: any) {
      setError(errorMessage(err, 'Failed to create the order'));
    } finally {
      setSaving(false);
    }
  };

  const field = 'w-full rounded-md border border-gray-300 bg-white px-3 py-2 text-sm';

  return (
    <form onSubmit={submit} className="space-y-4 rounded-xl border border-gray-200 bg-white p-4 shadow-sm">
      <h3 className="font-bold text-gray-900">New order</h3>

      <label className="block text-sm font-medium text-gray-700">Customer
        <select className={field} value={customerId} onChange={(e) => setCustomerId(e.target.value)}>
          <option value="">Choose...</option>
          {customers.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
        </select>
      </label>

      <label className="block text-sm font-medium text-gray-700">Load from warehouse
        <select className={field} value={locationId}
          onChange={(e) => { setLocationId(e.target.value); setLines([{ product_id: '', quantity: '1' }]); }}>
          <option value="">Choose...</option>
          {locations.map((l) => <option key={l.id} value={l.id}>{l.name}</option>)}
        </select>
      </label>

      <div className="space-y-2">
        <p className="text-sm font-medium text-gray-700">Products</p>
        {lines.map((line, i) => (
          <div key={i} className="flex gap-2">
            <select className={field} value={line.product_id} disabled={!locationId}
              onChange={(e) => setLine(i, { product_id: e.target.value })}>
              <option value="">Product...</option>
              {stockHere.map((row) => (
                <option key={row.product.id} value={row.product.id}>
                  {row.product.name} (available: {row.available_quantity})
                </option>
              ))}
            </select>
            <input className="w-20 rounded-md border border-gray-300 px-2 py-2 text-sm" type="number" min={1}
              value={line.quantity} onChange={(e) => setLine(i, { quantity: e.target.value })} />
            {lines.length > 1 && (
              <button type="button" aria-label="Remove line" onClick={() => setLines((p) => p.filter((_, x) => x !== i))}>
                <Trash2 className="h-4 w-4 text-gray-400" />
              </button>
            )}
          </div>
        ))}
        <button type="button" onClick={() => setLines((p) => [...p, { product_id: '', quantity: '1' }])}
          className="flex items-center text-sm font-medium text-blue-600">
          <Plus className="mr-1 h-4 w-4" /> Add product
        </button>
      </div>

      {error && <p className="whitespace-pre-line text-sm text-red-600">{error}</p>}

      <div className="flex gap-2">
        <button type="submit" disabled={saving}
          className="flex-1 rounded-lg bg-blue-600 py-2.5 text-sm font-bold text-white disabled:opacity-50">
          {saving ? 'Saving...' : 'Create order'}
        </button>
        {onCancel && (
          <button type="button" onClick={onCancel} className="rounded-lg border border-gray-300 px-4 text-sm text-gray-700">
            Cancel
          </button>
        )}
      </div>
    </form>
  );
};

export default OrderForm;
