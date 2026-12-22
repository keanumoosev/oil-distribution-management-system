import { useEffect, useState } from 'react';
import { Outlet, NavLink, useLocation } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { LayoutDashboard, Package, ShoppingCart, Users, Map, LogOut, Menu, X, Droplets, ScrollText } from 'lucide-react';

type NavItem = { name: string; path: string; icon: typeof Map; end?: boolean };
const NAV: NavItem[] = [
  { name: 'Dashboard', path: '/', icon: LayoutDashboard, end: true },
  { name: 'Inventory', path: '/inventory', icon: Package },
  { name: 'Orders', path: '/orders', icon: ShoppingCart },
  { name: 'Customers', path: '/customers', icon: Users },
  { name: 'Map View', path: '/map', icon: Map },
];
const ADMIN_NAV: NavItem[] = [{ name: 'Audit log', path: '/audit-log', icon: ScrollText }];

const SidebarContent = ({ onNavigate }: { onNavigate?: () => void }) => {
  const { user, logout } = useAuth();
  const initials = (user?.full_name ?? '?').split(' ').map((p) => p[0]).slice(0, 2).join('').toUpperCase();

  return (
    <div className="flex h-full flex-col">
      <div className="flex h-16 shrink-0 items-center gap-3 px-5">
        <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-blue-600 text-white"><Droplets className="h-5 w-5" aria-hidden /></span>
        <span className="text-base font-bold text-gray-900">Logistics System</span>
      </div>

      <nav aria-label="Main" className="flex-1 space-y-1 overflow-y-auto px-3 py-2">
        {(user?.role === 'admin' ? [...NAV, ...ADMIN_NAV] : NAV).map((item) => (
          <NavLink key={item.name} to={item.path} end={item.end} onClick={onNavigate}
            className={({ isActive }) =>
              `flex min-h-11 items-center gap-3 rounded-lg px-3 text-sm font-medium transition-colors focus-visible:outline-2 focus-visible:outline-blue-600 ${
                isActive ? 'bg-blue-50 text-blue-800' : 'text-gray-700 hover:bg-gray-100'}`}>
            <item.icon className="h-5 w-5 shrink-0" aria-hidden />
            {item.name}
          </NavLink>
        ))}
      </nav>

      <div className="shrink-0 border-t border-gray-200 p-3">
        <div className="mb-2 flex items-center gap-3 px-2 py-1">
          <span aria-hidden className="flex h-9 w-9 items-center justify-center rounded-full bg-gray-200 text-sm font-bold text-gray-700">{initials}</span>
          <div className="min-w-0">
            <p className="truncate text-sm font-semibold text-gray-900">{user?.full_name}</p>
            <p className="text-xs capitalize text-gray-600">{user?.role}</p>
          </div>
        </div>
        <button onClick={logout}
          className="flex min-h-11 w-full items-center gap-3 rounded-lg px-3 text-sm font-medium text-red-700 hover:bg-red-50 focus-visible:outline-2 focus-visible:outline-red-600">
          <LogOut className="h-5 w-5" aria-hidden /> Sign Out
        </button>
      </div>
    </div>
  );
};

const DashboardLayout = () => {
  const [open, setOpen] = useState(false);
  const { pathname } = useLocation();

  useEffect(() => { setOpen(false); }, [pathname]);
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => { if (e.key === 'Escape') setOpen(false); };
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, [open]);

  return (
    <div className="min-h-dvh bg-gray-100">
      <a href="#main" className="sr-only focus:not-sr-only focus:fixed focus:left-2 focus:top-2 focus:z-[70] focus:rounded-lg focus:bg-white focus:px-3 focus:py-2 focus:text-sm focus:font-semibold">
        Skip to content
      </a>

      {/* Desktop sidebar */}
      <aside className="fixed inset-y-0 left-0 z-30 hidden w-64 border-r border-gray-200 bg-white lg:block">
        <SidebarContent />
      </aside>

      {/* Mobile top bar + drawer */}
      <header className="sticky top-0 z-30 flex h-14 items-center gap-3 border-b border-gray-200 bg-white px-3 lg:hidden">
        <button onClick={() => setOpen(true)} aria-label="Open menu" aria-expanded={open}
          className="rounded-lg p-2 text-gray-700 hover:bg-gray-100 focus-visible:outline-2 focus-visible:outline-blue-600">
          <Menu className="h-6 w-6" aria-hidden />
        </button>
        <span className="font-bold text-gray-900">Logistics System</span>
      </header>

      {open && (
        <div className="fixed inset-0 z-40 lg:hidden">
          <div className="absolute inset-0 bg-black/50" onClick={() => setOpen(false)} aria-hidden />
          <div role="dialog" aria-modal="true" aria-label="Menu" className="absolute inset-y-0 left-0 w-72 max-w-[85vw] bg-white shadow-xl">
            <button onClick={() => setOpen(false)} aria-label="Close menu"
              className="absolute right-2 top-3 rounded-lg p-2 text-gray-600 hover:bg-gray-100 focus-visible:outline-2 focus-visible:outline-blue-600">
              <X className="h-5 w-5" aria-hidden />
            </button>
            <SidebarContent onNavigate={() => setOpen(false)} />
          </div>
        </div>
      )}

      <main id="main" className="px-4 py-6 sm:px-6 lg:ml-64 lg:px-8 lg:py-8">
        <div className="mx-auto max-w-6xl"><Outlet /></div>
      </main>
    </div>
  );
};

export default DashboardLayout;
