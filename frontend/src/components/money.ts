// Prices come from the API as strings (Decimal). Format them for display.
export const money = (value: string | number | null | undefined): string =>
  `${Number(value ?? 0).toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })} ₼`;

export const orderTotal = (order: { items: { quantity: number; unit_price: string | number }[] }): number =>
  order.items.reduce((sum, i) => sum + i.quantity * Number(i.unit_price), 0);

export const itemCount = (order: { items: { quantity: number }[] }): number =>
  order.items.reduce((sum, i) => sum + i.quantity, 0);
