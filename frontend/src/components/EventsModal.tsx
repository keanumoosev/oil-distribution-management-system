import { useEffect, useState } from 'react';
import { X } from 'lucide-react';
import { api } from '../services/api';
import { errorMessage } from './errors';

const LABELS: Record<string, string> = {
  created: 'Order created',
  confirmed: 'Confirmed',
  dispatched: 'Loaded and dispatched',
  delivered: 'Delivered',
  cancelled: 'Cancelled',
  load_checked: 'Load checked at warehouse',
  courier_changed: 'Courier changed by admin',
  handover_offered: 'Handover offered',
  handover_accepted: 'Handover accepted',
  handover_declined: 'Handover declined',
  handover_withdrawn: 'Handover withdrawn',
};

interface Props { orderId: string; orderNumber: string; onClose: () => void; }

const EventsModal = ({ orderId, orderNumber, onClose }: Props) => {
  const [events, setEvents] = useState<any[] | null>(null);
  const [error, setError] = useState('');

  useEffect(() => {
    api.get(`/orders/${orderId}/events`)
      .then((r) => setEvents(r.data))
      .catch((e) => setError(errorMessage(e, 'Failed to load history')));
  }, [orderId]);

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4" onClick={onClose}>
      <div className="max-h-[80vh] w-full max-w-lg overflow-y-auto rounded-xl bg-white p-5 shadow-xl" onClick={(e) => e.stopPropagation()}>
        <div className="mb-4 flex items-center justify-between">
          <h3 className="text-lg font-bold text-gray-900">History of {orderNumber}</h3>
          <button onClick={onClose} aria-label="Close"><X className="h-5 w-5 text-gray-500" /></button>
        </div>
        {error && <p className="text-sm text-red-600">{error}</p>}
        {!events && !error && <p className="text-sm text-gray-500">Loading...</p>}
        <ol className="space-y-3">
          {events?.map((ev) => (
            <li key={ev.id} className="border-l-2 border-blue-200 pl-3">
              <p className="text-sm font-medium text-gray-900">{LABELS[ev.action] ?? ev.action}</p>
              <p className="text-xs text-gray-500">
                {new Date(ev.created_at).toLocaleString()} · {ev.actor?.full_name ?? 'system'}
              </p>
              {ev.note && <p className="mt-1 text-sm text-gray-700">“{ev.note}”</p>}
            </li>
          ))}
        </ol>
        {events && events.length === 0 && <p className="text-sm text-gray-500">No events yet.</p>}
      </div>
    </div>
  );
};

export default EventsModal;
