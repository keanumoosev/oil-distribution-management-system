import { useCallback, useEffect, useMemo, useState } from 'react';
import { PackageSearch } from 'lucide-react';
import { api } from '../services/api';
import Modal from '../components/Modal';
import Button from '../components/Button';
import Card from '../components/Card';
import Badge from '../components/Badge';
import { Input, Select, FilterSelect } from '../components/Input';
import { Table, THead, Th, Td, TBody } from '../components/Table';
import { PageHeader, LoadingState, EmptyState, ErrorState } from '../components/States';
import { useToast } from '../components/Feedback';
import { errorMessage } from '../components/errors';

const LOW = 10;

const Inventory = () => {
  const toast = useToast();
  const [inventory, setInventory] = useState<any[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [loadError, setLoadError] = useState('');
  const [query, setQuery] = useState('');
  const [location, setLocation] = useState('');
  const [adjust, setAdjust] = useState<{ rowId: string; delta: string; reason: string } | null>(null);
  const [adjustError, setAdjustError] = useState('');
  const [saving, setSaving] = useState(false);

  const load = useCallback(async () => {
    try {
      setInventory((await api.get('/inventory')).data);
      setLoadError('');
    } catch (error) {
      setLoadError(errorMessage(error, 'Failed to load inventory'));
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => { load(); }, [load]);

  const locations = useMemo(() => {
    const seen = new Map<string, any>();
    inventory.forEach((r) => seen.set(r.location.id, r.location));
    return [...seen.values()];
  }, [inventory]);

  const shown = inventory.filter((r) => {
    const q = query.trim().toLowerCase();
    return (!location || r.location.id === location) &&
      (!q || r.product.name.toLowerCase().includes(q) || String(r.product.sku).toLowerCase().includes(q));
  });

  const submitAdjust = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!adjust) return;
    const row = inventory.find((r) => r.id === adjust.rowId);
    const delta = parseInt(adjust.delta, 10);
    if (!row) return setAdjustError('Choose a product.');
    if (!Number.isInteger(delta) || delta === 0) return setAdjustError('Enter a quantity other than 0 (negative removes stock).');
    if (!adjust.reason.trim()) return setAdjustError('Enter a short reason.');
    setSaving(true);
    setAdjustError('');
    try {
      await api.post('/inventory/adjust', { location_id: row.location_id, product_id: row.product_id, quantity_delta: delta, reason: adjust.reason.trim() });
      toast.success('Stock adjusted');
      setAdjust(null);
      await load();
    } catch (error) {
      setAdjustError(errorMessage(error, 'Failed to adjust the stock'));
    } finally {
      setSaving(false);
    }
  };

  const availBadge = (n: number) => <Badge tone={n < LOW ? 'red' : 'green'}>{n}</Badge>;

  return (
    <div className="space-y-6">
      <PageHeader title="Inventory Management" subtitle={`${inventory.length} stock lines`}
        actions={<Button icon={<PackageSearch className="h-4 w-4" aria-hidden />} onClick={() => { setAdjust({ rowId: '', delta: '', reason: '' }); setAdjustError(''); }}>Adjust Stock</Button>} />

      <div className="grid grid-cols-1 gap-3 sm:flex sm:flex-wrap sm:items-end">
        <div className="sm:w-72"><Input label="Search products" type="search" placeholder="Name or SKU" value={query} onChange={(e) => setQuery(e.target.value)} /></div>
        <FilterSelect label="Filter by location" value={location} onChange={(e) => setLocation(e.target.value)}>
          <option value="">All locations</option>
          {locations.map((l) => <option key={l.id} value={l.id}>{l.name}</option>)}
        </FilterSelect>
      </div>

      {isLoading ? <LoadingState label="Loading inventory..." /> : loadError ? <ErrorState message={loadError} onRetry={load} /> : shown.length === 0 ? (
        <Card><EmptyState title="No inventory records found" text={query || location ? 'Try clearing the filters.' : undefined} /></Card>
      ) : (
        <>
          <ul className="space-y-3 md:hidden">
            {shown.map((item) => (
              <li key={item.id}><Card className="space-y-2">
                <div className="flex items-start justify-between gap-2">
                  <div className="min-w-0">
                    <p className="font-bold text-gray-900">{item.product.name}</p>
                    <p className="text-xs text-gray-600">{item.product.sku} ({item.product.unit_capacity}{item.product.unit_of_measure}) · {item.location.name}</p>
                  </div>
                  {availBadge(item.available_quantity)}
                </div>
                <dl className="grid grid-cols-3 gap-2 text-center text-sm">
                  <div><dt className="text-xs text-gray-600">Physical</dt><dd className="font-semibold">{item.physical_quantity}</dd></div>
                  <div><dt className="text-xs text-gray-600">Reserved</dt><dd className="font-semibold text-amber-800">{item.reserved_quantity}</dd></div>
                  <div><dt className="text-xs text-gray-600">Available</dt><dd className="font-semibold text-green-800">{item.available_quantity}</dd></div>
                </dl>
              </Card></li>
            ))}
          </ul>
          <div className="hidden md:block">
            <Table>
              <THead><Th>SKU / Product</Th><Th>Location</Th><Th align="right">Physical Qty</Th><Th align="right">Reserved</Th><Th align="right">Available</Th></THead>
              <TBody>
                {shown.map((item) => (
                  <tr key={item.id} className="hover:bg-gray-50">
                    <Td>
                      <div className="font-semibold text-gray-900">{item.product.name}</div>
                      <div className="text-xs text-gray-600">{item.product.sku} ({item.product.unit_capacity}{item.product.unit_of_measure})</div>
                    </Td>
                    <Td>{item.location.name}</Td>
                    <Td align="right" className="font-medium">{item.physical_quantity}</Td>
                    <Td align="right" className="font-medium text-amber-800">{item.reserved_quantity}</Td>
                    <Td align="right">{availBadge(item.available_quantity)}</Td>
                  </tr>
                ))}
              </TBody>
            </Table>
          </div>
        </>
      )}

      {adjust && (
        <Modal title="Adjust Stock" onClose={() => setAdjust(null)}>
          <form onSubmit={submitAdjust} className="space-y-4" noValidate>
            <Select label="Product and location" value={adjust.rowId} onChange={(e) => setAdjust({ ...adjust, rowId: e.target.value })}>
              <option value="">Choose...</option>
              {inventory.map((r) => <option key={r.id} value={r.id}>{r.product.name} · {r.location.name} (physical {r.physical_quantity})</option>)}
            </Select>
            <Input label="Quantity change" type="number" inputMode="numeric" value={adjust.delta} hint="Positive adds stock, negative removes it."
              onChange={(e) => setAdjust({ ...adjust, delta: e.target.value })} />
            <Input label="Reason" maxLength={30} value={adjust.reason} hint="Up to 30 characters, for example: stock count"
              onChange={(e) => setAdjust({ ...adjust, reason: e.target.value })} />
            {adjustError && <p role="alert" className="whitespace-pre-line rounded-lg bg-red-50 p-3 text-sm font-medium text-red-900">{adjustError}</p>}
            <div className="flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
              <Button variant="secondary" onClick={() => setAdjust(null)}>Cancel</Button>
              <Button type="submit" loading={saving}>Apply change</Button>
            </div>
          </form>
        </Modal>
      )}
    </div>
  );
};

export default Inventory;
