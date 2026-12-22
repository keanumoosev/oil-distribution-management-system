import { Fragment, useCallback, useEffect, useRef, useState } from 'react';
import { ChevronDown, ChevronRight, ScrollText } from 'lucide-react';
import { api } from '../services/api';
import Badge from '../components/Badge';
import Button from '../components/Button';
import Card from '../components/Card';
import { Input, FilterSelect } from '../components/Input';
import { Table, THead, Th, Td, TBody } from '../components/Table';
import { PageHeader, LoadingState, EmptyState, ErrorState } from '../components/States';
import { errorMessage } from '../components/errors';

const PAGE_SIZE = 50;
const ENTITY_TYPES = ['customer', 'order', 'product', 'inventory', 'user', 'request'];
const ACTIONS = [
  'login', 'login_failed', 'request_rejected',
  'customer_created', 'customer_updated', 'customer_deleted', 'customer_reassigned',
  'product_created', 'stock_adjusted',
  'order_created', 'order_confirmed', 'order_dispatched', 'order_delivered', 'order_cancelled',
  'order_load_checked', 'order_courier_changed',
  'order_handover_offered', 'order_handover_accepted', 'order_handover_declined', 'order_handover_withdrawn',
];

interface AuditRow {
  id: string; created_at: string; actor_email: string | null; action: string; entity_type: string;
  entity_id: string | null; summary: string; details: Record<string, any> | null;
  method: string | null; path: string | null; status_code: number | null; ip: string | null;
}

const isChange = (v: any) => v && typeof v === 'object' && !Array.isArray(v) && 'old' in v && 'new' in v;
const show = (v: any) => (v === null || v === undefined || v === '' ? '(empty)' : typeof v === 'object' ? JSON.stringify(v) : String(v));
const tone = (a: string) => (a === 'login_failed' || a === 'request_rejected' ? 'red' : a.endsWith('deleted') || a.endsWith('cancelled') ? 'amber' : a === 'login' ? 'gray' : 'blue');

const Details = ({ row }: { row: AuditRow }) => (
  <div className="space-y-3 text-sm">
    {row.details && Object.keys(row.details).length > 0 ? (
      <dl className="grid gap-x-4 gap-y-1 sm:grid-cols-[max-content_1fr]">
        {Object.entries(row.details).map(([key, value]) => (
          <Fragment key={key}>
            <dt className="font-semibold text-gray-800">{key}</dt>
            <dd className="break-words text-gray-700">
              {isChange(value) ? <><span className="text-red-800 line-through">{show(value.old)}</span> → <span className="font-medium text-green-800">{show(value.new)}</span></> : show(value)}
            </dd>
          </Fragment>
        ))}
      </dl>
    ) : <p className="text-gray-600">No extra details.</p>}
    <p className="text-xs text-gray-600">
      {[row.method && `${row.method} ${row.path ?? ''}`, row.status_code && `status ${row.status_code}`, row.ip && `IP ${row.ip}`, row.entity_id && `id ${row.entity_id}`].filter(Boolean).join(' · ')}
    </p>
  </div>
);

const AuditLog = () => {
  const [items, setItems] = useState<AuditRow[]>([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [loadingMore, setLoadingMore] = useState(false);
  const [error, setError] = useState('');
  const [open, setOpen] = useState<Set<string>>(new Set());

  const [search, setSearch] = useState('');
  const [entityType, setEntityType] = useState('');
  const [action, setAction] = useState('');
  const [dateFrom, setDateFrom] = useState('');
  const [dateTo, setDateTo] = useState('');
  const [reloadKey, setReloadKey] = useState(0);
  const requestId = useRef(0);

  const fetchPage = useCallback(async (skip: number) => {
    const params: Record<string, string | number> = { skip, limit: PAGE_SIZE };
    if (search.trim()) params.search = search.trim();
    if (entityType) params.entity_type = entityType;
    if (action) params.action = action;
    if (dateFrom) params.date_from = dateFrom;
    if (dateTo) params.date_to = dateTo;
    const { data } = await api.get('/audit-log', { params });
    return data as { total: number; items: AuditRow[] };
  }, [search, entityType, action, dateFrom, dateTo, reloadKey]);

  // Reload from the first page whenever a filter changes (typing in the search box is debounced).
  useEffect(() => {
    const id = ++requestId.current;
    const timer = setTimeout(async () => {
      setLoading(true);
      try {
        const page = await fetchPage(0);
        if (id !== requestId.current) return;
        setItems(page.items); setTotal(page.total); setOpen(new Set()); setError('');
      } catch (e) {
        if (id === requestId.current) setError(errorMessage(e, 'Failed to load the audit log'));
      } finally {
        if (id === requestId.current) setLoading(false);
      }
    }, 300);
    return () => clearTimeout(timer);
  }, [fetchPage]);

  const loadMore = async () => {
    setLoadingMore(true);
    try {
      const page = await fetchPage(items.length);
      setItems((prev) => [...prev, ...page.items]);
      setTotal(page.total);
    } catch (e) {
      setError(errorMessage(e, 'Failed to load more'));
    } finally {
      setLoadingMore(false);
    }
  };

  const toggle = (id: string) => setOpen((prev) => { const n = new Set(prev); n.has(id) ? n.delete(id) : n.add(id); return n; });
  const when = (iso: string) => new Date(iso).toLocaleString();

  return (
    <div className="space-y-5">
      <PageHeader title="Audit log" subtitle="Who changed what, and when. Visible to administrators only." />

      <Card>
        <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
          <Input label="Search" type="search" placeholder="Summary, e-mail, id or path" value={search} onChange={(e) => setSearch(e.target.value)} />
          <div>
            <span className="mb-1 block text-sm font-medium text-gray-800">Entity</span>
            <FilterSelect label="Entity type" value={entityType} onChange={(e) => setEntityType(e.target.value)}>
              <option value="">All entities</option>
              {ENTITY_TYPES.map((t) => <option key={t} value={t}>{t}</option>)}
            </FilterSelect>
          </div>
          <div>
            <span className="mb-1 block text-sm font-medium text-gray-800">Action</span>
            <FilterSelect label="Action" value={action} onChange={(e) => setAction(e.target.value)}>
              <option value="">All actions</option>
              {ACTIONS.map((a) => <option key={a} value={a}>{a}</option>)}
            </FilterSelect>
          </div>
          <Input label="From" type="date" value={dateFrom} max={dateTo || undefined} onChange={(e) => setDateFrom(e.target.value)} />
          <Input label="To" type="date" value={dateTo} min={dateFrom || undefined} onChange={(e) => setDateTo(e.target.value)} />
        </div>
      </Card>

      {error && <ErrorState message={error} onRetry={() => setReloadKey((k) => k + 1)} />}

      {loading ? <LoadingState label="Loading audit log..." /> : items.length === 0 && !error ? (
        <Card><EmptyState icon={<ScrollText className="h-6 w-6" aria-hidden />} title="No entries" text="Nothing matches these filters." /></Card>
      ) : items.length > 0 && (
        <>
          <Table>
            <THead><Th /><Th>Time</Th><Th>Who</Th><Th>Action</Th><Th>What</Th></THead>
            <TBody>
              {items.map((row) => {
                const isOpen = open.has(row.id);
                return (
                  <Fragment key={row.id}>
                    <tr>
                      <Td className="w-10">
                        <button type="button" onClick={() => toggle(row.id)} aria-expanded={isOpen} aria-label={isOpen ? 'Hide details' : 'Show details'}
                          className="flex h-9 w-9 items-center justify-center rounded-lg text-gray-700 hover:bg-gray-100 focus-visible:outline-2 focus-visible:outline-blue-600">
                          {isOpen ? <ChevronDown className="h-4 w-4" aria-hidden /> : <ChevronRight className="h-4 w-4" aria-hidden />}
                        </button>
                      </Td>
                      <Td className="whitespace-nowrap">{when(row.created_at)}</Td>
                      <Td>{row.actor_email ?? <span className="text-gray-500">anonymous</span>}</Td>
                      <Td><Badge tone={tone(row.action) as any}>{row.action}</Badge></Td>
                      <Td>{row.summary}</Td>
                    </tr>
                    {isOpen && <tr className="bg-gray-50"><td colSpan={5} className="px-4 py-3"><Details row={row} /></td></tr>}
                  </Fragment>
                );
              })}
            </TBody>
          </Table>
          <div className="flex flex-wrap items-center justify-between gap-3">
            <p className="text-sm text-gray-600">Showing {items.length} of {total}</p>
            {items.length < total && <Button variant="secondary" loading={loadingMore} onClick={loadMore}>Load more</Button>}
          </div>
        </>
      )}
    </div>
  );
};

export default AuditLog;
