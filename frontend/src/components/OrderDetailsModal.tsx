import { Phone, MapPin, UserRound } from 'lucide-react';
import Modal from './Modal';
import Button from './Button';
import StatusBadge from './StatusBadge';
import { money, orderTotal, itemCount } from './money';

interface Props {
  order: any;
  courierName?: string;
  onClose: () => void;
  onHistory?: () => void;
}

// Everything an order contains: customer, products with size, quantity, unit price, line totals and the order total.
const OrderDetailsModal = ({ order, courierName, onClose, onHistory }: Props) => (
  <Modal title={order.order_number} size="lg" onClose={onClose}
    footer={<>
      {onHistory && <Button variant="secondary" onClick={onHistory}>History</Button>}
      <Button onClick={onClose}>Close</Button>
    </>}>
    <div className="space-y-5">
      <div className="flex flex-wrap items-center gap-2 text-sm text-gray-700">
        <StatusBadge status={order.status} />
        <span>Created {new Date(order.created_at).toLocaleString()}</span>
      </div>

      <section aria-label="Customer" className="space-y-1.5 rounded-lg bg-gray-50 p-3 text-sm text-gray-800">
        <p className="font-semibold text-gray-900">{order.customer?.name}</p>
        {order.customer?.address && <p className="flex items-start gap-2"><MapPin className="mt-0.5 h-4 w-4 shrink-0 text-gray-500" aria-hidden />{order.customer.address}</p>}
        {order.customer?.phone && (
          <p className="flex items-center gap-2"><Phone className="h-4 w-4 shrink-0 text-gray-500" aria-hidden />
            <a className="font-medium text-blue-700 underline" href={`tel:${order.customer.phone}`}>{order.customer.phone}</a></p>
        )}
        {courierName && <p className="flex items-center gap-2"><UserRound className="h-4 w-4 shrink-0 text-gray-500" aria-hidden />Courier: {courierName}</p>}
      </section>

      <section aria-label="Items">
        <h3 className="mb-2 text-sm font-semibold text-gray-900">Items ({order.items.length} product{order.items.length === 1 ? '' : 's'}, {itemCount(order)} units)</h3>

        {/* Phone: one block per item */}
        <ul className="space-y-2 sm:hidden">
          {order.items.map((it: any) => (
            <li key={it.id} className="rounded-lg border border-gray-200 p-3 text-sm">
              <p className="font-semibold text-gray-900">{it.product.name}</p>
              <p className="text-xs text-gray-600">{it.product.sku} · {it.product.unit_capacity}{it.product.unit_of_measure}</p>
              <div className="mt-2 flex items-center justify-between text-gray-800">
                <span>{it.quantity} × {money(it.unit_price)}</span>
                <span className="font-bold text-gray-900">{money(it.quantity * Number(it.unit_price))}</span>
              </div>
            </li>
          ))}
        </ul>

        {/* Laptop: table */}
        <div className="hidden overflow-hidden rounded-lg border border-gray-200 sm:block">
          <table className="w-full text-left text-sm text-gray-800">
            <thead className="bg-gray-50 text-xs uppercase tracking-wide text-gray-700">
              <tr>
                <th scope="col" className="px-3 py-2 font-semibold">Product</th>
                <th scope="col" className="px-3 py-2 text-right font-semibold">Qty</th>
                <th scope="col" className="px-3 py-2 text-right font-semibold">Unit price</th>
                <th scope="col" className="px-3 py-2 text-right font-semibold">Total</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-gray-200">
              {order.items.map((it: any) => (
                <tr key={it.id}>
                  <td className="px-3 py-2">
                    <p className="font-medium text-gray-900">{it.product.name}</p>
                    <p className="text-xs text-gray-600">{it.product.sku} · {it.product.unit_capacity}{it.product.unit_of_measure}{it.product.brand ? ` · ${it.product.brand}` : ''}</p>
                  </td>
                  <td className="px-3 py-2 text-right">{it.quantity}</td>
                  <td className="px-3 py-2 text-right">{money(it.unit_price)}</td>
                  <td className="px-3 py-2 text-right font-semibold text-gray-900">{money(it.quantity * Number(it.unit_price))}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>

        <div className="mt-3 flex items-center justify-between rounded-lg bg-blue-50 px-4 py-3">
          <span className="font-semibold text-blue-900">Order total</span>
          <span className="text-xl font-bold text-blue-900">{money(orderTotal(order))}</span>
        </div>
      </section>
    </div>
  </Modal>
);

export default OrderDetailsModal;
