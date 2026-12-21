import { useEffect, useState } from 'react';
import { api } from '../services/api';
import { errorMessage } from './errors';
import Modal from './Modal';
import Button from './Button';
import { LoadingState, ErrorState, EmptyState } from './States';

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
    <Modal title={`History of ${orderNumber}`} onClose={onClose} footer={<Button variant="secondary" onClick={onClose}>Close</Button>}>
      {error && <ErrorState message={error} />}
      {!events && !error && <LoadingState label="Loading history..." />}
      {events && events.length === 0 && <EmptyState title="No events yet." />}
      <ol className="space-y-4">
        {events?.map((ev) => (
          <li key={ev.id} className="border-l-2 border-blue-300 pl-4">
            <p className="text-sm font-semibold text-gray-900">{LABELS[ev.action] ?? ev.action}</p>
            <p className="text-xs text-gray-600">{new Date(ev.created_at).toLocaleString()} · {ev.actor?.full_name ?? 'system'}</p>
            {ev.note && <p className="mt-1 text-sm text-gray-700">“{ev.note}”</p>}
          </li>
        ))}
      </ol>
    </Modal>
  );
};

export default EventsModal;
