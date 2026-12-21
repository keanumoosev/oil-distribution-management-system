import { AlertCircle, Inbox, Loader2 } from 'lucide-react';
import Button from './Button';
import Card from './Card';

export const PageHeader = ({ title, subtitle, actions }: { title: string; subtitle?: string; actions?: React.ReactNode }) => (
  <div className="flex flex-wrap items-start justify-between gap-3">
    <div>
      <h1 className="text-2xl font-bold text-gray-900">{title}</h1>
      {subtitle && <p className="mt-1 text-sm text-gray-600">{subtitle}</p>}
    </div>
    {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
  </div>
);

export const LoadingState = ({ label = 'Loading...' }: { label?: string }) => (
  <div role="status" className="flex items-center justify-center gap-3 py-16 text-gray-600">
    <Loader2 className="h-5 w-5 animate-spin" aria-hidden />
    <span>{label}</span>
  </div>
);

export const EmptyState = ({ title, text, action, icon }: { title: string; text?: string; action?: React.ReactNode; icon?: React.ReactNode }) => (
  <div className="flex flex-col items-center px-4 py-12 text-center">
    <div className="mb-3 rounded-full bg-gray-100 p-3 text-gray-500">{icon ?? <Inbox className="h-6 w-6" aria-hidden />}</div>
    <p className="font-semibold text-gray-900">{title}</p>
    {text && <p className="mt-1 max-w-sm text-sm text-gray-600">{text}</p>}
    {action && <div className="mt-4">{action}</div>}
  </div>
);

export const ErrorState = ({ message, onRetry }: { message: string; onRetry?: () => void }) => (
  <Card role="alert" className="border-red-200 bg-red-50">
    <div className="flex flex-wrap items-center gap-3">
      <AlertCircle className="h-5 w-5 shrink-0 text-red-700" aria-hidden />
      <p className="flex-1 text-sm font-medium text-red-900">{message}</p>
      {onRetry && <Button variant="secondary" size="sm" onClick={onRetry}>Try again</Button>}
    </div>
  </Card>
);
