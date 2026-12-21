import { useEffect, useMemo, useState } from 'react';
import { Plus, Trash2 } from 'lucide-react';
import { api } from '../services/api';
import { errorMessage } from './errors';
import { Input, Select } from './Input';
import Button from './Button';
import { LoadingState } from './States';

interface Line { product_id: string; quantity: string; }
interface Props { onCreated: () => void; onCancel?: () => void; }

// Creates a draft order. The backend gives the order to the customer's courier,
// and a courier only sees their own customers, so no courier field is needed here.
const OrderForm = ({ onCreated, onCancel }: Props) => {
  const [customers, setCustomers] = useState<any[]>([]);
  const [inventory, setInventory] = useState<any[]>([]);
  const [ready, setReady] = useState(false);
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
      .catch((e) => setError(errorMessage(e, 'Failed to load customers and stock')))
      .finally(() => setReady(true));
  }, []);

  const locations = useMemo(() => {
    const seen = new Map<string, any>();
    inventory.forEach((row) => seen.set(row.location.id, row.location));
    return [...seen.values()];
  }, [inventory]);

  useEffect(() => {
    if (!locationId && locations.length === 1) setLocationId(locations[0].id);
  }, [locations, locationId]);

  const stockHere = useMemo(() => inventory.filter((row) => row.location.id === locationId), [inventory, locationId]);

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

  if (!ready) return <LoadingState />;

  return (
    <form onSubmit={submit} className="space-y-4" noValidate>
      <Select label="Customer" value={customerId} onChange={(e) => setCustomerId(e.target.value)} required>
        <option value="">Choose...</option>
        {customers.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
      </Select>

      <Select label="Load from warehouse" value={locationId} required
        onChange={(e) => { setLocationId(e.target.value); setLines([{ product_id: '', quantity: '1' }]); }}>
        <option value="">Choose...</option>
        {locations.map((l) => <option key={l.id} value={l.id}>{l.name}</option>)}
      </Select>

      <fieldset className="space-y-3">
        <legend className="mb-1 text-sm font-medium text-gray-800">Products</legend>
        {lines.map((line, i) => (
          <div key={i} className="flex items-end gap-2">
            <div className="flex-1">
              <Select label={`Product ${i + 1}`} value={line.product_id} disabled={!locationId}
                onChange={(e) => setLine(i, { product_id: e.target.value })}>
                <option value="">{locationId ? 'Product...' : 'Choose a warehouse first'}</option>
                {stockHere.map((row) => (
                  <option key={row.product.id} value={row.product.id}>{row.product.name} (available: {row.available_quantity})</option>
                ))}
              </Select>
            </div>
            <div className="w-24">
              <Input label="Qty" type="number" inputMode="numeric" min={1} value={line.quantity}
                onChange={(e) => setLine(i, { quantity: e.target.value })} />
            </div>
            {lines.length > 1 && (
              <Button variant="ghost" aria-label={`Remove product ${i + 1}`} onClick={() => setLines((p) => p.filter((_, x) => x !== i))}>
                <Trash2 className="h-4 w-4" aria-hidden />
              </Button>
            )}
          </div>
        ))}
        <Button variant="ghost" size="sm" icon={<Plus className="h-4 w-4" aria-hidden />}
          onClick={() => setLines((p) => [...p, { product_id: '', quantity: '1' }])}>Add product</Button>
      </fieldset>

      {error && <p role="alert" className="whitespace-pre-line rounded-lg bg-red-50 p-3 text-sm font-medium text-red-900">{error}</p>}

      <div className="flex flex-col-reverse gap-2 pt-2 sm:flex-row sm:justify-end">
        {onCancel && <Button variant="secondary" onClick={onCancel}>Cancel</Button>}
        <Button type="submit" loading={saving}>{saving ? 'Saving...' : 'Create order'}</Button>
      </div>
    </form>
  );
};

export default OrderForm;
