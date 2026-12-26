'use client';

import { useCallback, useEffect, useState } from 'react';
import { catalogEndpoints } from '@/config/api';
import { ApiError, RequestAbortedError, ensureAwake, errorMessage, request } from '@/services/api';
import type { CatalogEntry } from '@/types';

// Dernière liste RÉELLE reçue du backend, gardée dans le navigateur pour s'afficher aussitôt (utile sur mobile lent
// ou quand l'API gratuite dort). Ce n'est jamais une donnée inventée : elle est datée et signalée comme « enregistrée ».
const CACHE_KEY = 'dak.catalog.list.v2';

interface Cached {
  savedAt: string;
  data: CatalogEntry[];
}

function readCache(): Cached | null {
  try {
    const raw = window.localStorage.getItem(CACHE_KEY);
    const parsed = raw ? (JSON.parse(raw) as Cached) : null;
    return parsed && Array.isArray(parsed.data) && typeof parsed.savedAt === 'string' ? parsed : null;
  } catch {
    return null;
  }
}

function writeCache(data: CatalogEntry[]) {
  try {
    window.localStorage.setItem(CACHE_KEY, JSON.stringify({ savedAt: new Date().toISOString(), data }));
  } catch {
    /* stockage plein ou interdit : sans effet */
  }
}

export type CatalogPhase = 'idle' | 'waking' | 'loading' | 'done' | 'failed';

async function fetchList(): Promise<CatalogEntry[]> {
  let last: unknown;
  for (let i = 0; i < 2; i += 1) {
    try {
      return await request<CatalogEntry[]>(catalogEndpoints.list, { timeoutMs: 60_000 });
    } catch (e) {
      last = e;
      const retryable = e instanceof ApiError && (e.status === 0 || e.status >= 502);
      if (!retryable || i === 1) break;
      await new Promise((resolve) => setTimeout(resolve, 3000));
    }
  }
  throw last;
}

export function useCatalogList() {
  const [data, setData] = useState<CatalogEntry[] | null>(null);
  const [cachedAt, setCachedAt] = useState<string | null>(null); // non nul : affichage de la dernière liste enregistrée
  const [phase, setPhase] = useState<CatalogPhase>('idle');
  const [error, setError] = useState<string | null>(null);
  const [elapsed, setElapsed] = useState(0);
  const [tick, setTick] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    const cached = readCache();
    if (cached) {
      setData(cached.data);
      setCachedAt(cached.savedAt);
    }
    setError(null);
    setPhase('waking');
    setElapsed(0);
    const started = Date.now();
    const timer = setInterval(() => setElapsed(Math.floor((Date.now() - started) / 1000)), 1000);

    (async () => {
      try {
        await ensureAwake(controller.signal);
        setPhase('loading');
        const fresh = await fetchList();
        if (controller.signal.aborted) return;
        setData(fresh);
        setCachedAt(null);
        writeCache(fresh);
        setPhase('done');
      } catch (e) {
        if (controller.signal.aborted || e instanceof RequestAbortedError) return;
        setError(errorMessage(e));
        setPhase('failed');
      } finally {
        clearInterval(timer);
      }
    })();

    return () => {
      controller.abort();
      clearInterval(timer);
    };
  }, [tick]);

  // Connexion mobile retrouvée : on relance automatiquement.
  useEffect(() => {
    const onOnline = () => setTick((t) => t + 1);
    window.addEventListener('online', onOnline);
    return () => window.removeEventListener('online', onOnline);
  }, []);

  const reload = useCallback(() => setTick((t) => t + 1), []);
  const busy = phase === 'waking' || phase === 'loading' || phase === 'idle';
  return { data, cachedAt, phase, busy, error, elapsed, reload };
}
