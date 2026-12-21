import { Package, AlertTriangle, ClipboardList, Truck } from 'lucide-react';
import { Link } from 'react-router-dom';
import { api } from '../services/api';
import { useAsync } from '../hooks/useAsync';
import Card from '../components/Card';
import Badge from '../components/Badge';
import { Table, THead, Th, Td, TBody } from '../components/Table';
import { PageHeader, LoadingState, EmptyState, ErrorState } from '../components/States';

const LOW_STOCK_LIMIT = 10;

const StatCard = ({ icon: Icon, label, value, tone, to }: { icon: any; label: string; value: number; tone: string; to: string }) => (
  <Link to={to} className="group rounded-xl focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-600">
    <Card className="h-full transition-shadow group-hover:shadow-md">
      <div className="flex items-center gap-3">
        <span className={`flex h-10 w-10 items-center justify-center rounded-lg ${tone}`}><Icon className="h-5 w-5" aria-hidden /></span>
        <p className="text-sm font-medium text-gray-700">{label}</p>
      </div>
      <p className="mt-3 text-3xl font-bold text-gray-900">{value}</p>
    </Card>
  </Link>
);

const Dashboard = () => {
  const { data, loading, error, reload } = useAsync(async () => {
    const [inv, orders] = await Promise.all([api.get('/inventory'), api.get('/orders')]);
    return { inventory: inv.data as any[], orders: orders.data as any[] };
  }, 'Failed to load the dashboard');

  if (loading) return <LoadingState label="Loading dashboard..." />;
  if (error || !data) return <ErrorState message={error || 'No data'} onRetry={reload} />;

  const lowStockItems = data.inventory.filter((i) => i.available_quantity < LOW_STOCK_LIMIT);
  const open = data.orders.filter((o) => o.status === 'draft' || o.status === 'confirmed').length;
  const onRoad = data.orders.filter((o) => o.status === 'dispatched').length;

  return (
    <div className="space-y-6">
      <PageHeader title="Overview" subtitle="Stock levels and orders at a glance" />

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard icon={Package} label="Total Inventory Items" value={data.inventory.length} tone="bg-blue-100 text-blue-800" to="/inventory" />
        <StatCard icon={AlertTriangle} label="Low Stock Alerts" value={lowStockItems.length} tone="bg-amber-100 text-amber-900" to="/inventory" />
        <StatCard icon={ClipboardList} label="Open Orders" value={open} tone="bg-gray-200 text-gray-800" to="/orders" />
        <StatCard icon={Truck} label="Out for Delivery" value={onRoad} tone="bg-green-100 text-green-900" to="/orders" />
      </div>

      <section aria-labelledby="low-stock-title" className="space-y-3">
        <h2 id="low-stock-title" className="text-lg font-semibold text-gray-900">Low Stock Products</h2>
        {lowStockItems.length === 0 ? (
          <Card><EmptyState title="All stock levels are healthy." text={`Nothing is below ${LOW_STOCK_LIMIT} available units.`} /></Card>
        ) : (
          <>
            {/* Phone: card list */}
            <ul className="space-y-2 md:hidden">
              {lowStockItems.map((item) => (
                <li key={item.id}><Card className="flex items-center justify-between gap-3">
                  <div className="min-w-0">
                    <p className="truncate font-medium text-gray-900">{item.product.name} ({item.product.unit_capacity}{item.product.unit_of_measure})</p>
                    <p className="text-sm text-gray-600">{item.location.name}</p>
                  </div>
                  <Badge tone="red">{item.available_quantity} left</Badge>
                </Card></li>
              ))}
            </ul>
            <div className="hidden md:block">
              <Table>
                <THead><Th>Product</Th><Th>Location</Th><Th align="right">Available Qty</Th></THead>
                <TBody>
                  {lowStockItems.map((item) => (
                    <tr key={item.id}>
                      <Td className="font-medium text-gray-900">{item.product.name} ({item.product.unit_capacity}{item.product.unit_of_measure})</Td>
                      <Td>{item.location.name}</Td>
                      <Td align="right"><span className="font-bold text-red-700">{item.available_quantity}</span></Td>
                    </tr>
                  ))}
                </TBody>
              </Table>
            </div>
          </>
        )}
      </section>
    </div>
  );
};

export default Dashboard;
