import Card from './Card';

// Desktop table inside a card. On phones pages show a card list instead (see Orders / Customers / Inventory).
export const Table = ({ children, className = '' }: { children: React.ReactNode; className?: string }) => (
  <Card padded={false} className={`overflow-hidden ${className}`}>
    <div className="overflow-x-auto">
      <table className="w-full text-left text-sm text-gray-700">{children}</table>
    </div>
  </Card>
);

export const THead = ({ children }: { children: React.ReactNode }) => (
  <thead className="bg-gray-50 text-xs uppercase tracking-wide text-gray-700"><tr>{children}</tr></thead>
);

export const Th = ({ children, align = 'left' }: { children?: React.ReactNode; align?: 'left' | 'right' }) => (
  <th scope="col" className={`px-4 py-3 font-semibold ${align === 'right' ? 'text-right' : ''}`}>{children}</th>
);

export const Td = ({ children, align = 'left', className = '' }: { children?: React.ReactNode; align?: 'left' | 'right'; className?: string }) => (
  <td className={`px-4 py-3 ${align === 'right' ? 'text-right' : ''} ${className}`}>{children}</td>
);

export const TBody = ({ children }: { children: React.ReactNode }) => <tbody className="divide-y divide-gray-200">{children}</tbody>;
