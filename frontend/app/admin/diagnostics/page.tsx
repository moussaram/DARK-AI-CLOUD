'use client';

import { useEffect, useState } from 'react';
import { PlayCircle } from 'lucide-react';
import { useService } from '@/hooks/use-service';
import { reportActionError } from '@/lib/notify';
import { getTestAllStatus, listDiagnostics, startTestAll, testModel } from '@/services/lab';
import type { LabDiagnostic, LabTestAllStatus } from '@/types';
import { CategoryBadge } from '@/components/models/category';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { DataTable, type Column } from '@/components/ui/data-table';
import { ErrorState, Notice, PageHeader, Skeleton } from '@/components/ui/states';
import { useToast } from '@/components/ui/toast';

const when = (iso: string) => new Date(iso).toLocaleString('fr-FR');

export default function DiagnosticsPage() {
  const { data, source, loading, error, reload } = useService(listDiagnostics, 'admin-diagnostics');
  const { push } = useToast();
  const [busy, setBusy] = useState<string | null>(null);
  const [run, setRun] = useState<LabTestAllStatus | null>(null);

  useEffect(() => {
    if (!run?.running) return;
    const timer = setInterval(async () => {
      try {
        const next = await getTestAllStatus();
        setRun(next);
        if (!next.running) reload();
      } catch {
        setRun(null);
      }
    }, 3000);
    return () => clearInterval(timer);
  }, [run?.running, reload]);

  const test = async (slug: string) => {
    setBusy(slug);
    try {
      const r = await testModel(slug);
      push({
        title: r.ok ? `Test réussi : ${slug}` : `Test échoué : ${slug}`,
        description: r.ok ? `${r.durationMs ?? '?'} ms` : (r.errorMessage ?? r.errorCode ?? 'Erreur inconnue'),
        variant: r.ok ? 'success' : 'error',
      });
      reload();
    } catch (e) {
      reportActionError(push, e, 'Test du modèle');
    } finally {
      setBusy(null);
    }
  };

  const all = async () => {
    try {
      setRun(await startTestAll());
    } catch (e) {
      reportActionError(push, e, 'Test global');
    }
  };

  const columns: Column<LabDiagnostic & { id: string }>[] = [
    { key: 'model', header: 'Modèle', sortValue: (r) => r.name, render: (r) => (
      <div className="min-w-0"><p className="font-medium text-white">{r.name}</p><p className="font-mono text-xs text-slate-500">{r.model}</p></div>
    ) },
    { key: 'cat', header: 'Catégorie', render: (r) => <CategoryBadge category={r.category as 'text'} /> },
    { key: 'prov', header: 'Fournisseur', render: (r) => (r.providers.length ? r.providers.join(', ') : 'Moteur par défaut') },
    { key: 'status', header: 'Statut', render: (r) => <Badge tone={r.status === 'available' ? 'green' : 'neutral'}>{r.status}</Badge> },
    { key: 'func', header: 'Fonctionnel', render: (r) => (
      <Badge tone={r.functional ? 'green' : r.lastTest ? 'red' : 'neutral'}>
        {r.functional ? 'Oui (test réel réussi)' : r.lastTest ? 'Non' : 'Non vérifié'}
      </Badge>
    ) },
    { key: 'last', header: 'Dernier test réel', render: (r) => (r.lastTest ? (
      <div className="text-xs">
        <p>{when(r.lastTest.createdAt)} · {r.lastTest.durationMs !== null ? `${r.lastTest.durationMs} ms` : '—'}</p>
        {!r.lastTest.ok && <p className="text-red-300">{r.lastTest.errorMessage ?? r.lastTest.errorCode}</p>}
      </div>
    ) : <span className="text-xs text-slate-500">Jamais testé</span>) },
    { key: 'issues', header: 'Problèmes', render: (r) => (r.issues.length ? (
      <ul className="space-y-0.5 text-xs text-amber-300">{r.issues.map((i) => <li key={i}>{i}</li>)}</ul>
    ) : <span className="text-xs text-slate-500">Aucun</span>) },
    { key: 'act', header: 'Action', render: (r) => (
      <Button size="sm" variant="secondary" loading={busy === r.model} disabled={busy !== null} onClick={() => test(r.model)}>Tester</Button>
    ) },
  ];

  const rows = (data ?? []).map((d) => ({ ...d, id: d.model }));
  const down = rows.filter((r) => r.status !== 'available').length;
  const misconf = rows.filter((r) => r.misconfigured).length;

  return (
    <div>
      <PageHeader
        title="Model Testing & Diagnostics"
        description="Un modèle n'est « fonctionnel » qu'après un test d'inférence réel réussi (le moteur est réellement appelé). Les tests sont non facturés et enregistrés."
        source={source}
        actions={<Button onClick={all} loading={run?.running}><PlayCircle className="h-4 w-4" aria-hidden /> Tester tous les modèles disponibles</Button>}
      />
      {run && (
        <Notice tone="info" title="Test global">
          {run.running ? `En cours : ${run.done} / ${run.total} (2 requêtes simultanées au maximum pour ménager les quotas).` : `Terminé : ${run.done} / ${run.total}.`}
        </Notice>
      )}
      {data && (
        <p className="mb-3 text-sm text-slate-400">
          {rows.length} modèle(s) · {rows.filter((r) => r.functional).length} fonctionnel(s) · {down} indisponible(s) · {misconf} mal configuré(s)
        </p>
      )}
      {loading && <Skeleton className="h-64" />}
      {error && <ErrorState message={error} onRetry={reload} />}
      {data && (
        <DataTable rows={rows} columns={columns} pageSize={12} caption="Diagnostic des modèles"
          searchText={(r) => `${r.name} ${r.model} ${r.providers.join(' ')}`} searchPlaceholder="Rechercher un modèle…" />
      )}
    </div>
  );
}
