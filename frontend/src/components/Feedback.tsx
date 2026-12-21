import { createContext, useCallback, useContext, useRef, useState } from 'react';
import { CheckCircle2, Info, XCircle, X } from 'lucide-react';
import Modal from './Modal';
import Button from './Button';

// ---- Toasts: replace alert() -------------------------------------------------
type ToastKind = 'success' | 'error' | 'info';
interface Toast { id: number; kind: ToastKind; text: string; }
const ToastContext = createContext<(kind: ToastKind, text: string) => void>(() => {});
export const useToast = () => {
  const notify = useContext(ToastContext);
  return {
    success: (t: string) => notify('success', t),
    error: (t: string) => notify('error', t),
    info: (t: string) => notify('info', t),
  };
};

const TOAST_STYLE: Record<ToastKind, string> = {
  success: 'border-green-300 bg-green-50 text-green-900',
  error: 'border-red-300 bg-red-50 text-red-900',
  info: 'border-blue-300 bg-blue-50 text-blue-900',
};
const TOAST_ICON = { success: CheckCircle2, error: XCircle, info: Info };

// ---- Confirm dialog: replaces window.confirm() ------------------------------
interface ConfirmOptions { title: string; message?: string; confirmLabel?: string; danger?: boolean; }
const ConfirmContext = createContext<(o: ConfirmOptions) => Promise<boolean>>(() => Promise.resolve(false));
export const useConfirm = () => useContext(ConfirmContext);

export const FeedbackProvider = ({ children }: { children: React.ReactNode }) => {
  const [toasts, setToasts] = useState<Toast[]>([]);
  const nextId = useRef(1);
  const [pending, setPending] = useState<(ConfirmOptions & { resolve: (v: boolean) => void }) | null>(null);

  const dismiss = useCallback((id: number) => setToasts((t) => t.filter((x) => x.id !== id)), []);
  const notify = useCallback((kind: ToastKind, text: string) => {
    const id = nextId.current++;
    setToasts((t) => [...t.slice(-3), { id, kind, text }]);
    setTimeout(() => dismiss(id), kind === 'error' ? 7000 : 4000);
  }, [dismiss]);

  const confirm = useCallback((o: ConfirmOptions) => new Promise<boolean>((resolve) => setPending({ ...o, resolve })), []);
  const answer = (value: boolean) => { pending?.resolve(value); setPending(null); };

  return (
    <ToastContext.Provider value={notify}>
      <ConfirmContext.Provider value={confirm}>
        {children}

        <div aria-live="polite" className="pointer-events-none fixed inset-x-0 bottom-0 z-[60] flex flex-col items-center gap-2 p-4 sm:items-end">
          {toasts.map((t) => {
            const Icon = TOAST_ICON[t.kind];
            return (
              <div key={t.id} role={t.kind === 'error' ? 'alert' : 'status'}
                className={`pointer-events-auto flex w-full max-w-sm items-start gap-3 rounded-lg border p-3 text-sm shadow-lg ${TOAST_STYLE[t.kind]}`}>
                <Icon className="mt-0.5 h-5 w-5 shrink-0" aria-hidden />
                <p className="flex-1 whitespace-pre-line font-medium">{t.text}</p>
                <button type="button" onClick={() => dismiss(t.id)} aria-label="Dismiss message"><X className="h-4 w-4" aria-hidden /></button>
              </div>
            );
          })}
        </div>

        {pending && (
          <Modal title={pending.title} size="sm" onClose={() => answer(false)}
            footer={<>
              <Button variant="secondary" onClick={() => answer(false)}>Cancel</Button>
              <Button variant={pending.danger ? 'danger' : 'primary'} onClick={() => answer(true)}>{pending.confirmLabel ?? 'Confirm'}</Button>
            </>}>
            {pending.message && <p className="text-sm text-gray-700">{pending.message}</p>}
          </Modal>
        )}
      </ConfirmContext.Provider>
    </ToastContext.Provider>
  );
};
