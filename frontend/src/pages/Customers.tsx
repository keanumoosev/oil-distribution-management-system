import { useCallback, useEffect, useState } from 'react';
import { Plus, X } from 'lucide-react';
import { api } from '../services/api';
import { useAuth } from '../context/AuthContext';
import { errorMessage } from '../components/errors';

const Customers = () => {
  const { user } = useAuth();
  const isAdmin = user?.role === 'admin';
  const [customers, setCustomers] = useState<any[]>([]);
  const [couriers, setCouriers] = useState<any[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [showForm, setShowForm] = useState(false);
  const [form, setForm] = useState({ name: '', phone: '', address: '', courier_id: '' });
  const [formError, setFormError] = useState('');
  const [history, setHistory] = useState<{ customer: any; rows: any[] } | null>(null);
  const [editing, setEditing] = useState<any | null>(null);
  const [editForm, setEditForm] = useState({ name: '', phone: '', address: '' });
  const [editError, setEditError] = useState('');

  const load = useCallback(async () => {
    try {
      const [c, u] = await Promise.all([api.get('/customers'), api.get('/users/couriers')]);
      setCustomers(c.data);
      setCouriers(u.data);
    } catch (error) {
      console.error('Failed to fetch customers', error);
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => { load(); }, [load]);

  const courierName = (id?: string | null) => couriers.find((c) => c.id === id)?.full_name ?? 'Unassigned';
  const canSeeHistory = user?.role === 'admin' || user?.role === 'employee';

  const create = async (e: React.FormEvent) => {
    e.preventDefault();
    setFormError('');
    if (!form.courier_id) return setFormError('Choose the courier who owns this customer.');
    try {
      await api.post('/customers', {
        name: form.name.trim(), phone: form.phone.trim(), address: form.address.trim(), courier_id: form.courier_id,
      });
      setForm({ name: '', phone: '', address: '', courier_id: '' });
      setShowForm(false);
      await load();
    } catch (error: any) {
      setFormError(errorMessage(error, 'Failed to create the customer'));
    }
  };

  const reassign = async (customer: any, courierId: string) => {
    if (!courierId || courierId === customer.courier_id) return;
    if (!window.confirm(`Move ${customer.name} to ${courierName(courierId)}? Open orders stay with the old courier.`)) return;
    try {
      await api.put(`/customers/${customer.id}/courier`, { courier_id: courierId });
      await load();
    } catch (error: any) {
      alert(errorMessage(error, 'Failed to change the courier'));
    }
  };

  const startEdit = (customer: any) => {
    setEditing(customer);
    setEditForm({ name: customer.name, phone: customer.phone, address: customer.address });
    setEditError('');
  };

  const saveEdit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editing) return;
    try {
      await api.put(`/customers/${editing.id}`, {
        name: editForm.name.trim(), phone: editForm.phone.trim(), address: editForm.address.trim(),
      });
      setEditing(null);
      await load();
    } catch (error: any) {
      setEditError(errorMessage(error, 'Failed to save the changes'));
    }
  };

  const remove = async (customer: any) => {
    if (!window.confirm(`Delete ${customer.name}? This cannot be undone.`)) return;
    try {
      await api.delete(`/customers/${customer.id}`);
      await load();
    } catch (error: any) {
      alert(errorMessage(error, 'Failed to delete the customer'));
    }
  };

  const showHistory = async (customer: any) => {
    try {
      const r = await api.get(`/customers/${customer.id}/history`);
      setHistory({ customer, rows: r.data });
    } catch (error: any) {
      alert(errorMessage(error, 'Failed to load the history'));
    }
  };

  const input = 'w-full rounded-md border border-gray-300 bg-white px-3 py-2 text-sm';

  if (isLoading) return <div className="p-4 text-gray-500">Loading customers...</div>;

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h1 className="text-2xl font-bold text-gray-900">Customer Management</h1>
        <button onClick={() => setShowForm((v) => !v)}
          className="flex items-center rounded-md bg-blue-600 px-4 py-2 text-sm font-medium text-white hover:bg-blue-700">
          <Plus className="mr-2 h-4 w-4" /> New customer
        </button>
      </div>

      {showForm && (
        <form onSubmit={create} className="max-w-xl space-y-3 rounded-xl border border-gray-200 bg-white p-4 shadow-sm">
          <input className={input} placeholder="Name" required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
          <input className={input} placeholder="Phone" required value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} />
          <input className={input} placeholder="Address" required value={form.address} onChange={(e) => setForm({ ...form, address: e.target.value })} />
          <select className={input} value={form.courier_id} onChange={(e) => setForm({ ...form, courier_id: e.target.value })}>
            <option value="">Owned by courier...</option>
            {couriers.map((c) => <option key={c.id} value={c.id}>{c.full_name}</option>)}
          </select>
          {formError && <p className="whitespace-pre-line text-sm text-red-600">{formError}</p>}
          <button type="submit" className="rounded-md bg-blue-600 px-4 py-2 text-sm font-medium text-white">Save customer</button>
        </form>
      )}

      <div className="overflow-x-auto rounded-lg border border-gray-200 bg-white shadow-sm">
        <table className="w-full text-left text-sm text-gray-500">
          <thead className="bg-gray-50 text-xs uppercase text-gray-700">
            <tr>
              <th className="px-6 py-4 font-medium">Name</th>
              <th className="px-6 py-4 font-medium">Phone</th>
              <th className="px-6 py-4 font-medium">Address</th>
              <th className="px-6 py-4 font-medium">Courier</th>
              <th className="px-6 py-4 text-right font-medium"></th>
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-200">
            {customers.map((cust) => (
              <tr key={cust.id} className="hover:bg-gray-50">
                <td className="px-6 py-4 font-medium text-gray-900">{cust.name}</td>
                <td className="px-6 py-4">{cust.phone}</td>
                <td className="px-6 py-4">{cust.address}</td>
                <td className="px-6 py-4">
                  {isAdmin ? (
                    <select className="rounded-md border border-gray-300 bg-white px-2 py-1 text-sm" value={cust.courier_id ?? ''}
                      onChange={(e) => reassign(cust, e.target.value)}>
                      {!cust.courier_id && <option value="">Unassigned</option>}
                      {couriers.map((c) => <option key={c.id} value={c.id}>{c.full_name}</option>)}
                    </select>
                  ) : courierName(cust.courier_id)}
                </td>
                <td className="space-x-3 px-6 py-4 text-right">
                  <button onClick={() => startEdit(cust)} className="font-medium text-blue-600 hover:underline">Edit</button>
                  {canSeeHistory && <button onClick={() => showHistory(cust)} className="font-medium text-gray-500 hover:underline">History</button>}
                  {isAdmin && <button onClick={() => remove(cust)} className="font-medium text-red-600 hover:underline">Delete</button>}
                </td>
              </tr>
            ))}
            {customers.length === 0 && (
              <tr><td colSpan={5} className="px-6 py-8 text-center text-gray-500">No customers found.</td></tr>
            )}
          </tbody>
        </table>
      </div>

      {editing && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4" onClick={() => setEditing(null)}>
          <form onSubmit={saveEdit} className="w-full max-w-md space-y-3 rounded-xl bg-white p-5 shadow-xl" onClick={(e) => e.stopPropagation()}>
            <div className="mb-1 flex items-center justify-between">
              <h3 className="text-lg font-bold text-gray-900">Edit customer</h3>
              <button type="button" onClick={() => setEditing(null)} aria-label="Close"><X className="h-5 w-5 text-gray-500" /></button>
            </div>
            <input className={input} placeholder="Name" required value={editForm.name} onChange={(e) => setEditForm({ ...editForm, name: e.target.value })} />
            <input className={input} placeholder="Phone" required value={editForm.phone} onChange={(e) => setEditForm({ ...editForm, phone: e.target.value })} />
            <input className={input} placeholder="Address" required value={editForm.address} onChange={(e) => setEditForm({ ...editForm, address: e.target.value })} />
            {editError && <p className="whitespace-pre-line text-sm text-red-600">{editError}</p>}
            <button type="submit" className="w-full rounded-md bg-blue-600 px-4 py-2 text-sm font-medium text-white">Save changes</button>
          </form>
        </div>
      )}

      {history && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4" onClick={() => setHistory(null)}>
          <div className="max-h-[80vh] w-full max-w-lg overflow-y-auto rounded-xl bg-white p-5 shadow-xl" onClick={(e) => e.stopPropagation()}>
            <div className="mb-4 flex items-center justify-between">
              <h3 className="text-lg font-bold text-gray-900">Couriers of {history.customer.name}</h3>
              <button onClick={() => setHistory(null)} aria-label="Close"><X className="h-5 w-5 text-gray-500" /></button>
            </div>
            <ol className="space-y-3">
              {history.rows.map((row) => (
                <li key={row.id} className="border-l-2 border-blue-200 pl-3">
                  <p className="text-sm font-medium text-gray-900">{courierName(row.courier_id)}{!row.ended_at && ' (current)'}</p>
                  <p className="text-xs text-gray-500">
                    {new Date(row.assigned_at).toLocaleDateString()} – {row.ended_at ? new Date(row.ended_at).toLocaleDateString() : 'now'}
                  </p>
                  {row.note && <p className="mt-1 text-sm text-gray-700">“{row.note}”</p>}
                </li>
              ))}
            </ol>
          </div>
        </div>
      )}
    </div>
  );
};

export default Customers;
