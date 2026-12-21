import { useCallback, useEffect, useState } from 'react';
import { errorMessage } from '../components/errors';

// Loads data once (and again on reload()), exposing loading and error states for the page to render.
export function useAsync<T>(load: () => Promise<T>, fallbackMessage = 'Failed to load data') {
  const [data, setData] = useState<T | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const reload = useCallback(async () => {
    try {
      setData(await load());
      setError('');
    } catch (e) {
      setError(errorMessage(e, fallbackMessage));
    } finally {
      setLoading(false);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => { reload(); }, [reload]);

  return { data, loading, error, reload, setData };
}
