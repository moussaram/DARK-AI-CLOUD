'use client';

import Link from 'next/link';
import { useEffect, useState, type FormEvent } from 'react';
import { RefreshCw } from 'lucide-react';
import { useService } from '@/hooks/use-service';
import { reportActionError } from '@/lib/notify';
import {
  addCatalogEntry,
  getCatalogSyncStatus,
  listCatalogAdmin,
  registerCatalogEntry,
  startCatalogSync,
  type SyncProgress,
} from '@/services/catalog';
import type { CatalogEntry } from '@/types';
import { CategoryBadge } from '@/components/models/category';
import { Badge, type BadgeTone } from '@/components/ui/badge';
import { Button, buttonClasses } from '@/components/ui/button';
import { Card } from '@/components/ui/card';
import { DataTable, type Column } from '@/components/ui/data-table';
import { Field, Input, Select } from '@/components/ui/form';
import { ErrorState, Notice, PageHeader, Skeleton } from '@/components/ui/states';
import { useToast } from '@/components/ui/toast';

const syncTone: Record<string, BadgeTone> = { synced: 'green', pending: 'neutral', not_found: 'amber', error: 'red' };
const syncLabel: Record<string, string> = {
  synced: 'Synchronisée',
  pending: 'En attente',
  not_found: 'Introuvable sur Hugging Face',
  error: 'Erreur de lecture',
};

export default function AdminCatalogPage() {
  const { data, source, loading, error, reload } = useService(listCatalogAdmin, 'admin-catalog');
  const { push } = useToast();
  const [progress, setProgress] = useState<SyncProgress | null>(null);
  const [engineBySlug, setEngineBySlug] = useState<Record<string, string>>({});
  const [form, setForm] = useState({ repo: '', category: 'text', family: '' });

  useEffect(() => {
    if (!progress?.running) return;
    const timer = setInterval(async () => {
      try {
        const next = await getCatalogSyncStatus();
        setProgress(next);
        if (!next.running) reload();
      } catch {
        setProgress(null);
      }
    }, 3000);
    return () => clearInterval(timer);
  }, [progress?.running, reload]);

  const sync = async () => {
    try {
      setProgress(await startCatalogSync());
    } catch (e) {
      reportActionError(push, e, 'Synchronisation du catalogue');
    }
  };

  const register = async (entry: CatalogEntry) => {
    const engine = engineBySlug[entry.slug] ?? (entry.category === 'image' || entry.category === 'video' ? 'diffusers' : 'vllm');
    try {
      await registerCatalogEntry(entry.slug, engine);
      push({ title: 'Version enregistrée dans le registre', description: 'Statut « enregistré » : réglez le tarif puis installez-la via le Model Manager.', variant: 'success' });
      reload();
    } catch (e) {
      reportActionError(push, e, 'Enregistrement dans le registre');
    }
  };

  const add = async (event: FormEvent) => {
    event.preventDefault();
    try {
      await addCatalogEntry(form);
      push({ title: 'Version ajoutée', description: 'Lancez une synchronisation pour charger sa fiche.', variant: 'success' });
      setForm({ repo: '', category: 'text', family: '' });
      reload();
    } catch (e) {
      reportActionError(push, e, 'Ajout au catalogue');
    }
  };

  const columns: Column<CatalogEntry>[] = [
    { key: 'name', header: 'Version', sortValue: (r) => r.name, render: (r) => (
      <div className="min-w-0"><p className="font-medium text-white">{r.name}</p><p className="font-mono text-xs text-slate-500">{r.repo}</p></div>
    ) },
    { key: 'cat', header: 'Catégorie', render: (r) => <CategoryBadge category={r.category} /> },
    { key: 'family', header: 'Famille', sortValue: (r) => r.family, render: (r) => r.family },
    { key: 'sync', header: 'Source Hugging Face', render: (r) => (
      <Badge tone={syncTone[r.syncStatus ?? 'pending']}>{syncLabel[r.syncStatus ?? 'pending']}</Badge>
    ) },
    { key: 'inst', header: 'Installation', render: (r) => r.installationStatus },
    { key: 'actions', header: 'Actions', render: (r) =>
      r.syncStatus === 'synced' ? (
        <div className="flex flex-wrap items-center gap-2">
          <Link href={`/admin/catalog/${r.slug}`} className={buttonClasses('secondary', 'sm')}>Fiche complète</Link>
          {!r.registryModelId && (
            <>
              <Select aria-label="Moteur" className="h-8 w-28 text-xs" value={engineBySlug[r.slug] ?? ''}
                onChange={(e) => setEngineBySlug((m) => ({ ...m, [r.slug]: e.target.value }))}>
                <option value="">Moteur…</option>
                <option value="ollama">Ollama</option>
                <option value="vllm">vLLM</option>
                <option value="diffusers">Diffusers</option>
                <option value="comfyui">ComfyUI</option>
              </Select>
              <Button size="sm" variant="ghost" onClick={() => register(r)}>Enregistrer</Button>
            </>
          )}
        </div>
      ) : (
        <span className="text-xs text-slate-500">{r.syncError ?? '—'}</span>
      ) },
  ];

  return (
    <div>
      <PageHeader
        title="Catalogue des modèles"
        description="Fiches techniques officielles, une par version. Ouvrez la fiche complète avant d'enregistrer, d'installer ou de commercialiser une version."
        source={source}
        actions={
          <Button onClick={sync} loading={progress?.running}>
            <RefreshCw className="h-4 w-4" aria-hidden /> Synchroniser avec Hugging Face
          </Button>
        }
      />
      {progress && (
        <Notice tone="info" title="Synchronisation">
          {progress.running ? `En cours : ${progress.done} / ${progress.total} dépôts lus.` : `Terminée : ${progress.done} dépôts lus.`}
        </Notice>
      )}
      {loading && <Skeleton className="h-64" />}
      {error && <ErrorState message={error} onRetry={reload} />}
      {data && (
        <DataTable rows={data.map((e) => ({ ...e }))} columns={columns} pageSize={12}
          caption="Catalogue des versions de modèles" searchText={(r) => `${r.name} ${r.repo} ${r.family}`} searchPlaceholder="Rechercher une version…" />
      )}

      <Card className="mt-6 p-5">
        <h2 className="mb-1 text-base font-semibold text-white">Ajouter une version publiée récemment</h2>
        <p className="mb-4 text-sm text-slate-400">Saisissez l'identifiant exact du dépôt officiel Hugging Face ; la fiche sera lue à la prochaine synchronisation.</p>
        <form onSubmit={add} className="grid gap-3 sm:grid-cols-4">
          <Field label="Dépôt (organisation/nom)" htmlFor="cat-repo"><Input id="cat-repo" required value={form.repo} onChange={(e) => setForm({ ...form, repo: e.target.value })} placeholder="Qwen/Qwen3-8B" /></Field>
          <Field label="Catégorie" htmlFor="cat-category">
            <Select id="cat-category" value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })}>
              <option value="text">Text AI</option><option value="code">Code AI</option><option value="image">Image AI</option><option value="video">Video AI</option>
            </Select>
          </Field>
          <Field label="Famille" htmlFor="cat-family"><Input id="cat-family" required value={form.family} onChange={(e) => setForm({ ...form, family: e.target.value })} placeholder="Qwen" /></Field>
          <div className="flex items-end"><Button type="submit" className="w-full">Ajouter</Button></div>
        </form>
      </Card>
    </div>
  );
}
