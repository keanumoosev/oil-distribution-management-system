import { FilePen, CheckCircle2, Truck, PackageCheck, XCircle } from 'lucide-react';
import Badge from './Badge';

// One clear colour AND icon per order status (colour is never the only signal).
const STATUS: Record<string, { tone: 'gray' | 'amber' | 'blue' | 'green' | 'red'; label: string; icon: React.ReactNode }> = {
  draft: { tone: 'gray', label: 'Draft', icon: <FilePen className="h-3 w-3" aria-hidden /> },
  confirmed: { tone: 'amber', label: 'Confirmed', icon: <CheckCircle2 className="h-3 w-3" aria-hidden /> },
  dispatched: { tone: 'blue', label: 'Dispatched', icon: <Truck className="h-3 w-3" aria-hidden /> },
  delivered: { tone: 'green', label: 'Delivered', icon: <PackageCheck className="h-3 w-3" aria-hidden /> },
  cancelled: { tone: 'red', label: 'Cancelled', icon: <XCircle className="h-3 w-3" aria-hidden /> },
};

const StatusBadge = ({ status }: { status: string }) => {
  const s = STATUS[status];
  return s ? <Badge tone={s.tone} icon={s.icon}>{s.label}</Badge> : <Badge>{status}</Badge>;
};

export default StatusBadge;
