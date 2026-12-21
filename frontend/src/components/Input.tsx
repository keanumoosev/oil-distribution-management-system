import { useId } from 'react';

const CONTROL =
  'block w-full rounded-lg border bg-white px-3 py-2 text-sm text-gray-900 placeholder:text-gray-400 ' +
  'focus-visible:outline-2 focus-visible:outline-offset-0 focus-visible:outline-blue-600 disabled:bg-gray-100 disabled:text-gray-500 ' +
  'min-h-10';

interface FieldProps { label: string; hint?: string; error?: string; }

// Every control has a visible <label> linked by id; errors are announced with role="alert".
const withField = <P extends object>(render: (props: P, id: string, describedBy?: string, invalid?: boolean) => React.ReactNode) =>
  ({ label, hint, error, ...rest }: P & FieldProps) => {
    const id = useId();
    const describedBy = error ? `${id}-err` : hint ? `${id}-hint` : undefined;
    return (
      <div>
        <label htmlFor={id} className="mb-1 block text-sm font-medium text-gray-800">{label}</label>
        {render(rest as unknown as P, id, describedBy, !!error)}
        {hint && !error && <p id={`${id}-hint`} className="mt-1 text-xs text-gray-600">{hint}</p>}
        {error && <p id={`${id}-err`} role="alert" className="mt-1 text-xs font-medium text-red-700">{error}</p>}
      </div>
    );
  };

export const Input = withField<React.InputHTMLAttributes<HTMLInputElement>>(
  ({ className = '', ...p }, id, describedBy, invalid) => (
    <input id={id} aria-describedby={describedBy} aria-invalid={invalid || undefined}
      className={`${CONTROL} ${invalid ? 'border-red-500' : 'border-gray-300'} ${className}`} {...p} />
  ),
);

export const Select = withField<React.SelectHTMLAttributes<HTMLSelectElement>>(
  ({ className = '', children, ...p }, id, describedBy, invalid) => (
    <select id={id} aria-describedby={describedBy} aria-invalid={invalid || undefined}
      className={`${CONTROL} ${invalid ? 'border-red-500' : 'border-gray-300'} ${className}`} {...p}>
      {children}
    </select>
  ),
);

export const Textarea = withField<React.TextareaHTMLAttributes<HTMLTextAreaElement>>(
  ({ className = '', ...p }, id, describedBy, invalid) => (
    <textarea id={id} aria-describedby={describedBy} aria-invalid={invalid || undefined} rows={3}
      className={`${CONTROL} ${invalid ? 'border-red-500' : 'border-gray-300'} ${className}`} {...p} />
  ),
);

// A compact select for filter bars: the label is visually hidden but still read by screen readers.
export const FilterSelect = ({ label, children, ...p }: React.SelectHTMLAttributes<HTMLSelectElement> & { label: string }) => {
  const id = useId();
  return (
    <div>
      <label htmlFor={id} className="sr-only">{label}</label>
      <select id={id} className={`${CONTROL} border-gray-300`} {...p}>{children}</select>
    </div>
  );
};
