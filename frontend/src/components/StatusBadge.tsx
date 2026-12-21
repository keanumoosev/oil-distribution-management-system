const STYLES: Record<string, string> = {
  draft: 'bg-gray-100 text-gray-800',
  confirmed: 'bg-amber-100 text-amber-800',
  dispatched: 'bg-blue-100 text-blue-800',
  delivered: 'bg-green-100 text-green-800',
  cancelled: 'bg-red-100 text-red-800',
};

const StatusBadge = ({ status }: { status: string }) => (
  <span className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-medium capitalize ${STYLES[status] ?? 'bg-gray-100 text-gray-800'}`}>
    {status}
  </span>
);

export default StatusBadge;
