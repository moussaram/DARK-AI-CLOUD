'use client';

import { useCallback, useEffect, useState } from 'react';
import { Trash2 } from 'lucide-react';
import { USE_MOCKS } from '@/config/api';
import { errorMessage } from '@/services/api';
import { reportActionError } from '@/lib/notify';
import { cleanupStorage, getRecommendations, getStorageReport } from '@/services/admin';
import type { Recommendations, StorageReport } from '@/types';
import { Button } from '@/components/ui/button';
import { Card, CardBody, CardHeader } from '@/components/ui/card';
import { Notice } from '@/components/ui/states';
import { useToast } from '@/components/ui/toast';

const verdictLabel = { ok: 'Adapté', tight: 'Juste', too_heavy: 'Trop lourd' } as const;
const gb = (value: number | null) => (value === null ? 'inconnu' : `${value.toFixed(1)} Go`);

// Ressources de la machine du moteur d'IA, modèles adaptés, espace disque et nettoyage.
// Mode réel uniquement : en démonstration, aucune mesure n'existerait (et on n'en invente pas).
export function ResourcesPanel() {
  const { push } = useToast();
  const [rec, setRec] = useState<Recommendations | null>(null);
  const [storage, setStorage] = useState<StorageReport | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      setError(null);
      const [r, s] = await Promise.all([getRecommendations(), getStorageReport()]);
      setRec(r);
      setStorage(s);
    } catch (e) {
      setError(errorMessage(e));
    }
  }, []);

  useEffect(() => {
    if (!USE_MOCKS) void load();
  }, [load]);

  if (USE_MOCKS) return null;
  if (error) return <Notice tone="warning" title="Ressources indisponibles">{error}</Notice>;
  if (!rec || !storage) return null;

  const hw = rec.hardware;
  const cleanable = storage.tempFiles + storage.expiredMediaJobs;

  const onCleanup = async (removeOrphans: boolean) => {
    setBusy(true);
    try {
      const result = await cleanupStorage(removeOrphans);
      push({ title: 'Nettoyage terminé', description: `${result.freedGb.toFixed(2)} Go libérés.`, variant: 'success' });
      await load();
    } catch (e) {
      reportActionError(push, e, 'Nettoyage du stockage');
    } finally {
      setBusy(false);
    }
  };

  return (
    <Card className="mb-6">
      <CardHeader title="Ressources et modèles adaptés" />
      <CardBody className="space-y-4">
        <dl className="grid gap-3 text-sm sm:grid-cols-2 lg:grid-cols-4">
          <div><dt className="text-slate-500">RAM (libre / totale)</dt><dd>{gb(hw.ramAvailableGb)} / {gb(hw.ramTotalGb)}</dd></div>
          <div><dt className="text-slate-500">Processeur</dt><dd>{hw.cpuCores ?? 'inconnu'} cœurs</dd></div>
          <div>
            <dt className="text-slate-500">GPU</dt>
            <dd>{hw.gpus.length ? hw.gpus.map((g) => `${g.name} (${gb(g.vramFreeGb)} libres)`).join(', ') : 'Aucun'}</dd>
          </div>
          <div><dt className="text-slate-500">Disque libre</dt><dd>{gb(hw.diskFreeGb)} / {gb(hw.diskTotalGb)}</dd></div>
        </dl>
        {hw.notes.map((note) => <Notice key={note} tone="info">{note}</Notice>)}

        <Notice tone={rec.options.some((o) => o.recommended) ? 'success' : 'warning'} title="Recommandation">
          {rec.message}
        </Notice>
        <ul className="divide-y divide-ink-600 text-sm">
          {rec.options.map((o) => (
            <li key={o.slug} className="py-2">
              <p className="font-medium text-white">
                {o.name} · {o.diskGb} Go · {verdictLabel[o.fit.verdict]}
                {o.fit.mode && ` (${o.fit.mode.toUpperCase()})`}
                {o.recommended && ' · recommandé'}
              </p>
              <p className="text-xs text-slate-400">
                {o.license}
                {o.commercialUse !== 'yes' && ' — usage commercial non confirmé'}
                {o.note && ` — ${o.note}`}
              </p>
              {o.fit.reasons.filter((r) => o.fit.verdict !== 'ok' || r.includes('exécution')).map((r) => (
                <p key={r} className="text-xs text-slate-400">{r}</p>
              ))}
            </li>
          ))}
        </ul>
        <p className="text-xs text-slate-500">{rec.licenseNotice} Aucun modèle n&apos;est installé automatiquement.</p>

        <div className="flex flex-wrap items-center gap-3 border-t border-ink-600 pt-4 text-sm">
          <span className="text-slate-300">
            Modèles : {storage.modelsGb.toFixed(2)} Go · Médias : {storage.mediaGb.toFixed(2)} Go · À nettoyer :{' '}
            {storage.tempFiles} fichier(s) temporaire(s), {storage.expiredMediaJobs} résultat(s) expiré(s)
          </span>
          <Button size="sm" variant="secondary" loading={busy} disabled={cleanable === 0} onClick={() => void onCleanup(false)}>
            <Trash2 className="h-4 w-4" aria-hidden /> Nettoyer
          </Button>
          {storage.models.some((m) => m.status === null) && (
            <Button size="sm" variant="ghost" loading={busy} onClick={() => void onCleanup(true)}>
              Supprimer aussi les dossiers orphelins
            </Button>
          )}
        </div>
      </CardBody>
    </Card>
  );
}
