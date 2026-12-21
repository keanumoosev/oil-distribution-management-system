import { useCallback, useEffect, useMemo, useState } from 'react';
import { History, Pencil, Plus, Trash2, Users } from 'lucide-react';
import { api } from '../services/api';
import { useAuth } from '../context/AuthContext';
import Modal from '../components/Modal';
import Button from '../components/Button';
import Card from '../components/Card';
import { Input, Select, FilterSelect } from '../components/Input';
import { Table, THead, Th, Td, TBody } from '../components/Table';
import { PageHeader, LoadingState, EmptyState, ErrorState } from '../components/States';
import { useConfirm, useToast } from '../components/Feedback';
import { errorMessage } from '../components/errors';

const EMPTY = { name: '', phone: '', address: '', courier_id: '' };

const Customers = () => {
  const { user } = useAuth();
  const isAdmin = user?.role === 'admin';
  const canSeeHistory = user?.role === 'admin' || user?.role === 'employee';
  const confirm = useConfirm();
  const toast = useToast();

  const [customers, setCustomers] = useState<any[]>([]);
  const [couriers, setCouriers] = useState<any[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [loadError, setLoadError] = useState('');
  const [query, setQuery] = useState('');

  const [form, setForm] = useState<{ mode: 'create' | 'edit'; id?: string; values: typeof EMPTY } | null>(null);
  const [formError, setFormError] = useState('');
  const [saving, setSaving] = useState(false);
  const [history, setHistory] = useState<{ customer: any; rows: any[] } | null>(null);

  const load = useCallback(async () => {
    try {
      const [c, u] = await Promise.all([api.get('/customers'), api.get('/users/couriers')]);
      setCustomers(c.data);
      setCouriers(u.data);
      setLoadError('');
    } catch (error) {
      setLoadError(errorMessage(error, 'Failed to load customers'));
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => { load(); }, [load]);

  const courierName = (id?: string | null) => couriers.find((c) => c.id === id)?.full_name ?? 'Unassigned';
  const shown = useMemo(() => {
    const q = query.trim().toLowerCase();
    return q ? customers.filter((c) => [c.name, c.phone, c.address].some((v) => String(v).toLowerCase().includes(q))) : customers;
  }, [customers, query]);

  const openCreate = () => { setForm({ mode: 'create', values: { ...EMPTY } }); setFormError(''); };
  const openEdit = (c: any) => { setForm({ mode: 'edit', id: c.id, values: { name: c.name, phone: c.phone, address: c.address, courier_id: '' } }); setFormError(''); };
  const setValue = (key: keyof typeof EMPTY, value: string) => form && setForm({ ...form, values: { ...form.values, [key]: value } });

  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!form) return;
    const { name, phone, address, courier_id } = form.values;
    if (form.mode === 'create' && !courier_id && user?.role !== 'courier') return setFormError('Choose the courier who owns this customer.');
    setSaving(true);
    setFormError('');
    try {
      if (form.mode === 'create') {
        await api.post('/customers', { name: name.trim(), phone: phone.trim(), address: address.trim(), ...(courier_id ? { courier_id } : {}) });
        toast.success('Customer added');
      } else {
        await api.put(`/customers/${form.id}`, { name: name.trim(), phone: phone.trim(), address: address.trim() });
        toast.success('Changes saved');
      }
      setForm(null);
      await load();
    } catch (error) {
      setFormError(errorMessage(error, 'Failed to save the customer'));
    } finally {
      setSaving(false);
    }
  };

  const remove = async (customer: any) => {
    if (!(await confirm({ title: `Delete ${customer.name}?`, message: 'This cannot be undone. A customer who has orders cannot be deleted.', confirmLabel: 'Delete', danger: true }))) return;
    try {
      await api.delete(`/customers/${customer.id}`);
      toast.success(`${customer.name} deleted`);
      await load();
    } catch (error) {
      toast.error(errorMessage(error, 'Failed to delete the customer'));
    }
  };

  const reassign = async (customer: any, courierId: string) => {
    if (!courierId || courierId === customer.courier_id) return;
    if (!(await confirm({ title: `Move ${customer.name}?`, message: `New courier: ${courierName(courierId)}. Open orders stay with the old courier.`, confirmLabel: 'Move customer' }))) { await load(); return; }
    try {
      await api.put(`/customers/${customer.id}/courier`, { courier_id: courierId });
      toast.success('Courier changed');
      await load();
    } catch (error) {
      toast.error(errorMessage(error, 'Failed to change the courier'));
    }
  };

  const showHistory = async (customer: any) => {
    try {
      const r = await api.get(`/customers/${customer.id}/history`);
      setHistory({ customer, rows: r.data });
    } catch (error) {
      toast.error(errorMessage(error, 'Failed to load the history'));
    }
  };

  const courierCell = (cust: any) => isAdmin ? (
    <FilterSelect label={`Courier of ${cust.name}`} value={cust.courier_id ?? ''} onChange={(e) => reassign(cust, e.target.value)}>
      {!cust.courier_id && <option value="">Unassigned</option>}
      {couriers.map((c) => <option key={c.id} value={c.id}>{c.full_name}</option>)}
    </FilterSelect>
  ) : <>{courierName(cust.courier_id)}</>;

  const rowActions = (cust: any) => (
    <div className="flex flex-wrap items-center gap-1">
      <Button size="sm" variant="ghost" icon={<Pencil className="h-4 w-4" aria-hidden />} onClick={() => openEdit(cust)} aria-label={`Edit ${cust.name}`}>Edit</Button>
      {canSeeHistory && <Button size="sm" variant="ghost" icon={<History className="h-4 w-4" aria-hidden />} onClick={() => showHistory(cust)} aria-label={`History of ${cust.name}`}>History</Button>}
      {isAdmin && <Button size="sm" variant="ghost" className="text-red-700 hover:bg-red-50" icon={<Trash2 className="h-4 w-4" aria-hidden />} onClick={() => remove(cust)} aria-label={`Delete ${cust.name}`}>Delete</Button>}
    </div>
  );

  return (
    <div className="space-y-6">
      <PageHeader title="Customer Management" subtitle={`${customers.length} customer${customers.length === 1 ? '' : 's'}`}
        actions={<Button icon={<Plus className="h-4 w-4" aria-hidden />} onClick={openCreate}>New customer</Button>} />

      <div className="max-w-md"><Input label="Search customers" type="search" placeholder="Name, phone or address" value={query} onChange={(e) => setQuery(e.target.value)} /></div>

      {isLoading ? <LoadingState label="Loading customers..." /> : loadError ? <ErrorState message={loadError} onRetry={load} /> : shown.length === 0 ? (
        <Card><EmptyState icon={<Users className="h-6 w-6" aria-hidden />} title={query ? 'No customers match your search' : 'No customers found'}
          text={query ? 'Try a different name, phone or address.' : 'Add the first customer with the New customer button.'} /></Card>
      ) : (
        <>
          <ul className="space-y-3 md:hidden">
            {shown.map((cust) => (
              <li key={cust.id}><Card className="space-y-2">
                <p className="font-bold text-gray-900">{cust.name}</p>
                <p className="text-sm text-gray-700"><a className="font-medium text-blue-700 underline" href={`tel:${cust.phone}`}>{cust.phone}</a></p>
                <p className="text-sm text-gray-600">{cust.address}</p>
                <div className="text-sm text-gray-700"><span className="font-medium">Courier:</span> {courierCell(cust)}</div>
                {rowActions(cust)}
              </Card></li>
            ))}
          </ul>
          <div className="hidden md:block">
            <Table>
              <THead><Th>Name</Th><Th>Phone</Th><Th>Address</Th><Th>Courier</Th><Th /></THead>
              <TBody>
                {shown.map((cust) => (
                  <tr key={cust.id} className="hover:bg-gray-50">
                    <Td className="font-semibold text-gray-900">{cust.name}</Td>
                    <Td>{cust.phone}</Td>
                    <Td>{cust.address}</Td>
                    <Td>{courierCell(cust)}</Td>
                    <Td>{rowActions(cust)}</Td>
                  </tr>
                ))}
              </TBody>
            </Table>
          </div>
        </>
      )}

      {form && (
        <Modal title={form.mode === 'create' ? 'New customer' : 'Edit customer'} onClose={() => setForm(null)}>
          <form onSubmit={save} className="space-y-4">
            <Input label="Name" required value={form.values.name} onChange={(e) => setValue('name', e.target.value)} />
            <Input label="Phone" required type="tel" value={form.values.phone} onChange={(e) => setValue('phone', e.target.value)} />
            <Input label="Address" required value={form.values.address} onChange={(e) => setValue('address', e.target.value)} />
            {form.mode === 'create' && user?.role !== 'courier' && (
              <Select label="Owned by courier" required value={form.values.courier_id} onChange={(e) => setValue('courier_id', e.target.value)}>
                <option value="">Choose...</option>
                {couriers.map((c) => <option key={c.id} value={c.id}>{c.full_name}</option>)}
              </Select>
            )}
            {formError && <p role="alert" className="whitespace-pre-line rounded-lg bg-red-50 p-3 text-sm font-medium text-red-900">{formError}</p>}
            <div className="flex flex-col-reverse gap-2 sm:flex-row sm:justify-end">
              <Button variant="secondary" onClick={() => setForm(null)}>Cancel</Button>
              <Button type="submit" loading={saving}>{form.mode === 'create' ? 'Save customer' : 'Save changes'}</Button>
            </div>
          </form>
        </Modal>
      )}

      {history && (
        <Modal title={`Couriers of ${history.customer.name}`} onClose={() => setHistory(null)} footer={<Button variant="secondary" onClick={() => setHistory(null)}>Close</Button>}>
          <ol className="space-y-4">
            {history.rows.map((row) => (
              <li key={row.id} className="border-l-2 border-blue-300 pl-4">
                <p className="text-sm font-semibold text-gray-900">{courierName(row.courier_id)}{!row.ended_at && ' (current)'}</p>
                <p className="text-xs text-gray-600">{new Date(row.assigned_at).toLocaleDateString()} – {row.ended_at ? new Date(row.ended_at).toLocaleDateString() : 'now'}</p>
                {row.note && <p className="mt-1 text-sm text-gray-700">“{row.note}”</p>}
              </li>
            ))}
          </ol>
        </Modal>
      )}
    </div>
  );
};

export default Customers;
