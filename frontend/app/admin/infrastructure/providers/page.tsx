'use client';

import { useEffect, useState, type FormEvent } from 'react';
import { Plus } from 'lucide-react';
import { useService } from '@/hooks/use-service';
import { reportActionError } from '@/lib/notify';
import { listManagedModels } from '@/services/admin';
import {
  createProvider,
  deleteProvider,
  linkProviderModel,
  listProviderKinds,
  listProviders,
  testProvider,
  unlinkProviderModel,
  updateProvider,
} from '@/services/providers';
import type { InferenceProvider, ManagedModel, ProviderKind } from '@/types';
import { Badge, type BadgeTone } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card } from '@/components/ui/card';
import { Field, Input, Select, Textarea } from '@/components/ui/form';
import { ErrorState, Notice, PageHeader, Skeleton } from '@/components/ui/states';
import { useToast } from '@/components/ui/toast';

const UNKNOWN = 'Information non documentée';

const statusTone: Record<string, BadgeTone> = {
  online: 'green', offline: 'red', error: 'red', quota_exhausted: 'amber', unknown: 'neutral', manual: 'neutral',
};
const statusLabel: Record<string, string> = {
  online: 'Connecté', offline: 'Injoignable', error: 'En erreur', quota_exhausted: 'Quota épuisé',
  unknown: 'Jamais testé', manual: 'Manuel (non connectable)',
};

const show = (v: string | number | null | undefined, unit = '') => (v === null || v === undefined ? UNKNOWN : `${v}${unit}`);
const when = (iso: string | null) => (iso ? new Date(iso).toLocaleString('fr-FR') : 'Jamais');

const GRADIO_EXAMPLE = '{\n  "space_id": "utilisateur/mon-space",\n  "api_name": "chat",\n  "inputs": ["{prompt}", "{max_tokens}"],\n  "output_index": 0\n}';

export default function ProvidersPage() {
  const { data, source, loading, error, reload } = useService(listProviders, 'admin-providers');
  const { data: models } = useService(listManagedModels, 'admin-providers-models');
  const { push } = useToast();
  const [kinds, setKinds] = useState<ProviderKind[]>([]);
  const [busy, setBusy] = useState<string | null>(null);
  const [pick, setPick] = useState<Record<string, { model: string; remote: string }>>({});
  const [form, setForm] = useState({
    kind: 'ollama', slug: '', name: '', baseUrl: '', secretEnv: '', config: GRADIO_EXAMPLE,
    gpu: '', vramGb: '', ramGb: '', timeLimitS: '',
  });

  useEffect(() => {
    listProviderKinds().then(setKinds).catch(() => setKinds([]));
  }, []);

  const kind = kinds.find((k) => k.key === form.kind);
  const run = async (key: string, title: string, fn: () => Promise<unknown>, ok?: string) => {
    setBusy(key);
    try {
      await fn();
      if (ok) push({ title: ok, variant: 'success' });
      reload();
    } catch (e) {
      reportActionError(push, e, title);
    } finally {
      setBusy(null);
    }
  };

  const num = (v: string) => (v.trim() === '' ? undefined : Number(v));

  const add = async (event: FormEvent) => {
    event.preventDefault();
    let config: Record<string, unknown> | undefined;
    if (form.kind === 'zerogpu') {
      try {
        config = JSON.parse(form.config) as Record<string, unknown>;
      } catch {
        push({ title: 'Configuration Gradio invalide', description: 'Le JSON est mal formé.', variant: 'error' });
        return;
      }
    }
    const hardware: Record<string, unknown> = {};
    if (form.gpu) hardware.gpu = form.gpu;
    if (num(form.vramGb) !== undefined) hardware.vram_gb = num(form.vramGb);
    if (num(form.ramGb) !== undefined) hardware.ram_gb = num(form.ramGb);
    if (num(form.timeLimitS) !== undefined) hardware.time_limit_s = num(form.timeLimitS);
    await run('create', 'Ajout du fournisseur', () =>
      createProvider({
        slug: form.slug, name: form.name, kind: form.kind,
        baseUrl: form.baseUrl || undefined,
        secretEnv: form.secretEnv || undefined,
        config, hardware,
      }), 'Fournisseur ajouté (désactivé) : testez la connexion avant de l’activer.');
  };

  const testIt = (p: InferenceProvider) =>
    run(`test-${p.slug}`, 'Test de connexion', async () => {
      const r = await testProvider(p.slug);
      push({ title: r.status === 'online' ? 'Connexion réussie' : 'Connexion échouée', description: r.detail,
        variant: r.status === 'online' ? 'success' : 'error' });
    });

  return (
    <div>
      <PageHeader
        title="Serveurs d'inférence"
        description="Machines et services qui exécutent réellement les modèles. Aucune valeur n'est inventée : ce qu'un fournisseur ne communique pas reste « Information non documentée »."
        source={source}
      />
      <Notice tone="warning" title="Offres gratuites : expérimentales, pas permanentes">
        ZeroGPU a un quota GPU quotidien par compte ; Google Colab gratuit n’est pas un serveur (le service web y est interdit).
        Aucun repli vers un fournisseur payant n’existe ; si aucun fournisseur n’est disponible, le client reçoit une erreur claire.
      </Notice>

      {loading && <Skeleton className="mt-4 h-48" />}
      {error && <ErrorState message={error} onRetry={reload} />}
      {data && data.length === 0 && (
        <Notice tone="info" title="Aucun fournisseur configuré">
          Les modèles non associés utilisent le moteur Ollama défini par l’environnement du backend (chemin historique).
        </Notice>
      )}

      <div className="mt-4 space-y-4">
        {data?.map((p) => {
          const sel = pick[p.slug] ?? { model: '', remote: '' };
          const loaded = (p.resources.loadedModels as string[] | undefined) ?? null;
          return (
            <Card key={p.slug} className="space-y-4 p-5">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="min-w-0">
                  <h2 className="text-lg font-semibold text-white">{p.name}</h2>
                  <p className="font-mono text-xs text-slate-500">{p.slug} · {p.kindName}</p>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <Badge tone={statusTone[p.status]}>{statusLabel[p.status] ?? p.status}</Badge>
                  <Badge tone={p.enabled ? 'green' : 'neutral'}>{p.enabled ? 'Activé' : 'Désactivé'}</Badge>
                </div>
              </div>

              <dl className="grid gap-x-6 gap-y-2 text-sm sm:grid-cols-2 lg:grid-cols-3">
                {([
                  ['Type de matériel', show(p.hardware.hardwareType ?? (p.resources.spaceHardware as string | undefined))],
                  ['GPU disponible', show(p.hardware.gpu)],
                  ['VRAM disponible', show(p.hardware.vramGb, ' Go')],
                  ['RAM disponible', show(p.hardware.ramGb, ' Go')],
                  ['Limite de temps', show(p.hardware.timeLimitS, ' s')],
                  ['Quota restant', UNKNOWN],
                  ['Dernière vérification', when(p.lastCheckedAt)],
                  ['Jeton (variable Render)', p.secretEnv ? `${p.secretEnv} — ${p.secretConfigured ? 'définie' : 'ABSENTE'}` : 'Aucun'],
                  ['Streaming', p.streaming ? 'Oui' : 'Non pris en charge'],
                ] as [string, string][]).map(([k, v]) => (
                  <div key={k}><dt className="text-xs text-slate-500">{k}</dt><dd className="text-slate-200">{v}</dd></div>
                ))}
              </dl>
              <p className="text-xs text-slate-400">Limites gratuites : {p.freeLimits}</p>
              {p.suspendedUntil && <p className="text-xs text-amber-300">Suspendu jusqu’à {when(p.suspendedUntil)} (quota).</p>}
              {loaded && <p className="text-xs text-slate-400">Modèles chargés en mémoire : {loaded.length ? loaded.join(', ') : 'aucun'}</p>}

              <div>
                <p className="mb-1 text-xs font-medium text-slate-300">Modèles compatibles (associés)</p>
                {p.models.length === 0 ? (
                  <p className="text-xs text-slate-500">Aucun modèle associé.</p>
                ) : (
                  <ul className="flex flex-wrap gap-2">
                    {p.models.map((m) => (
                      <li key={m.modelSlug} className="flex items-center gap-2 rounded-lg bg-ink-800 px-2 py-1 text-xs">
                        <span className="font-mono">{m.modelSlug}{m.remoteName ? ` → ${m.remoteName}` : ''}</span>
                        <button className="text-red-400 hover:underline" disabled={busy !== null}
                          onClick={() => run(`un-${p.slug}-${m.modelSlug}`, 'Dissociation', () => unlinkProviderModel(p.slug, m.modelSlug))}>
                          retirer
                        </button>
                      </li>
                    ))}
                  </ul>
                )}
                {p.routable && (
                  <div className="mt-2 flex flex-wrap items-center gap-2">
                    <Select aria-label="Modèle à associer" className="h-8 w-56 text-xs" value={sel.model}
                      onChange={(e) => setPick((s) => ({ ...s, [p.slug]: { ...sel, model: e.target.value } }))}>
                      <option value="">Associer un modèle…</option>
                      {(models ?? []).map((m: ManagedModel) => <option key={m.id} value={m.id}>{m.name}</option>)}
                    </Select>
                    {p.kind === 'ollama' && (
                      <Input aria-label="Tag côté serveur" className="h-8 w-56 text-xs" placeholder="Tag Ollama (ex. qwen2.5-coder:1.5b)"
                        value={sel.remote} onChange={(e) => setPick((s) => ({ ...s, [p.slug]: { ...sel, remote: e.target.value } }))} />
                    )}
                    <Button size="sm" variant="secondary" disabled={!sel.model || busy !== null}
                      onClick={() => run(`ln-${p.slug}`, 'Association', () => linkProviderModel(p.slug, sel.model, sel.remote))}>
                      Associer
                    </Button>
                  </div>
                )}
              </div>

              {p.errors.length > 0 && (
                <details className="text-xs text-slate-400">
                  <summary className="cursor-pointer text-red-300">Erreurs récentes ({p.errors.length})</summary>
                  <ul className="mt-1 space-y-1">{p.errors.map((e) => <li key={e.at}>{when(e.at)} — {e.message}</li>)}</ul>
                </details>
              )}

              <div className="flex flex-wrap gap-2">
                {p.routable && (
                  <Button size="sm" loading={busy === `test-${p.slug}`} onClick={() => testIt(p)}>Tester la connexion</Button>
                )}
                {p.routable && (
                  <Button size="sm" variant="secondary" disabled={busy !== null || (!p.enabled && p.status !== 'online')}
                    onClick={() => run(`en-${p.slug}`, p.enabled ? 'Désactivation' : 'Activation', () => updateProvider(p.slug, { enabled: !p.enabled }))}>
                    {p.enabled ? 'Désactiver' : 'Activer'}
                  </Button>
                )}
                <Button size="sm" variant="danger" disabled={busy !== null}
                  onClick={() => { if (window.confirm(`Supprimer la configuration « ${p.name} » ?`)) run(`del-${p.slug}`, 'Suppression', () => deleteProvider(p.slug), 'Configuration supprimée'); }}>
                  Supprimer
                </Button>
              </div>
            </Card>
          );
        })}
      </div>

      <Card className="mt-6 p-5">
        <h2 className="mb-1 text-lg font-semibold text-white">Ajouter un fournisseur</h2>
        {kind && <p className="mb-3 text-xs text-slate-400">{kind.notes}</p>}
        <form onSubmit={add} className="grid gap-4 sm:grid-cols-2">
          <Field label="Type" htmlFor="p-kind">
            <Select id="p-kind" value={form.kind} onChange={(e) => setForm({ ...form, kind: e.target.value })}>
              {kinds.map((k) => <option key={k.key} value={k.key}>{k.name}</option>)}
            </Select>
          </Field>
          <Field label="Identifiant" htmlFor="p-slug" hint="minuscules, chiffres, tirets">
            <Input id="p-slug" required value={form.slug} onChange={(e) => setForm({ ...form, slug: e.target.value })} />
          </Field>
          <Field label="Nom" htmlFor="p-name">
            <Input id="p-name" required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} />
          </Field>
          {form.kind !== 'colab_manual' && (
            <Field label={form.kind === 'zerogpu' ? 'Adresse du Space (https://….hf.space)' : 'Adresse https du serveur'} htmlFor="p-url">
              <Input id="p-url" required value={form.baseUrl} onChange={(e) => setForm({ ...form, baseUrl: e.target.value })} />
            </Field>
          )}
          {form.kind !== 'colab_manual' && (
            <Field label="Nom de la variable Render du jeton" htmlFor="p-env"
              hint="Doit commencer par PROVIDER_. Le jeton se saisit dans Render, jamais ici.">
              <Input id="p-env" placeholder="PROVIDER_MON_SERVEUR" value={form.secretEnv}
                onChange={(e) => setForm({ ...form, secretEnv: e.target.value })} />
            </Field>
          )}
          {form.kind === 'zerogpu' && (
            <div className="sm:col-span-2">
              <Field label="Appel Gradio du Space (JSON)" htmlFor="p-cfg" hint="Propre à chaque Space : voir « Utiliser via l’API » dans le Space. Placeholders : {prompt} {system} {max_tokens} {temperature}.">
                <Textarea id="p-cfg" rows={6} className="font-mono text-xs" value={form.config}
                  onChange={(e) => setForm({ ...form, config: e.target.value })} />
              </Field>
            </div>
          )}
          {form.kind !== 'colab_manual' && (
            <>
              <Field label="GPU (déclaré, facultatif)" htmlFor="p-gpu"><Input id="p-gpu" value={form.gpu} onChange={(e) => setForm({ ...form, gpu: e.target.value })} /></Field>
              <Field label="VRAM en Go (facultatif)" htmlFor="p-vram"><Input id="p-vram" type="number" min="0" value={form.vramGb} onChange={(e) => setForm({ ...form, vramGb: e.target.value })} /></Field>
              <Field label="RAM en Go (facultatif)" htmlFor="p-ram"><Input id="p-ram" type="number" min="0" value={form.ramGb} onChange={(e) => setForm({ ...form, ramGb: e.target.value })} /></Field>
              <Field label="Limite de temps par requête, en s (facultatif)" htmlFor="p-time"><Input id="p-time" type="number" min="0" value={form.timeLimitS} onChange={(e) => setForm({ ...form, timeLimitS: e.target.value })} /></Field>
            </>
          )}
          <div className="sm:col-span-2">
            <Button type="submit" loading={busy === 'create'}><Plus className="h-4 w-4" aria-hidden /> Ajouter (désactivé)</Button>
          </div>
        </form>
      </Card>
    </div>
  );
}
