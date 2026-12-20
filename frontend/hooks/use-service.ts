'use client';

import { useCallback, useEffect, useRef, useState } from 'react';
import type { DataSource, ServiceResult } from '@/types';
import { errorMessage } from '@/services/api';

interface ServiceState<T> {
  data: T | null;
  source: DataSource | null;
  loading: boolean;
  error: string | null;
  reload: () => void;
  setData: (updater: (previous: T) => T) => void;
}

// Charge une donnée via un service et expose les états loading / error / source.
// `key` relance le chargement lorsqu'il change (ex. période sélectionnée).
export function useService<T>(fetcher: () => Promise<ServiceResult<T>>, key: string = ''): ServiceState<T> {
  const fetcherRef = useRef(fetcher);
  useEffect(() => {
    fetcherRef.current = fetcher;
  });

  const [data, setDataState] = useState<T | null>(null);
  const [source, setSource] = useState<DataSource | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [tick, setTick] = useState(0);

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    setError(null);
    fetcherRef
      .current()
      .then((result) => {
        if (cancelled) return;
        setDataState(result.data);
        setSource(result.source);
      })
      .catch((e: unknown) => {
        if (!cancelled) setError(errorMessage(e));
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [key, tick]);

  const reload = useCallback(() => setTick((t) => t + 1), []);
  const setData = useCallback((updater: (previous: T) => T) => {
    setDataState((prev) => (prev === null ? prev : updater(prev)));
  }, []);

  return { data, source, loading, error, reload, setData };
}
