'use client';

import { useState, type FormEvent } from 'react';
import { CheckCircle2, Plus, XCircle } from 'lucide-react';
import { categoryMeta } from '@/config/site';
import { useService } from '@/hooks/use-service';
import { reportActionError } from '@/lib/notify';
import { validateHfRepo, validateModelId } from '@/lib/validation';
import {
  getModelLogs,
  getModelResources,
  listManagedModels,
  registerManagedModel,
  runManagerAction,
  setModelPublished,
} from '@/services/admin';
import type { ManagedModel, ManagerAction, ManagerCheck, ModelCategory, ModelLogs, ModelResources } from '@/types';
import { DeployStatusBadge, DownloadStatusBadge } from '@/components/admin/badges';
import { ResourcesPanel } from '@/components/admin/resources-panel';
import { CategoryBadge } from '@/components/models/category';
import { Button } from '@/components/ui/button';
import { Card } from '@/components/ui/card';
import { DataTable, type Column } from '@/components/ui/data-table';
import { Field, Input, Select } from '@/components/ui/form';
import { Modal } from '@/components/ui/modal';
import { Progress } from '@/components/ui/progress';
import { ErrorState, Notice, PageHeader, Skeleton } from '@/components/ui/states';
import { useToast } from '@/components/ui/toast';

const actionLabels: Record<ManagerAction, string> = {
  verify: 'Vérifier',
  download: 'Télécharger',
  cancel: 'Annuler le téléchargement',
  deploy: 'Déployer',
  stop: 'Arrêter',
  restart: 'Redémarrer',
  test: 'Tester (inférence réelle)',
  delete: 'Supprimer',
};

function availableActions(m: ManagedModel): ManagerAction[] {
  const actions: ManagerAction[] = ['verify'];
  if (m.download.status === 'none' || m.download.status === 'failed' || m.download.status === 'cancelled') actions.push('download');
  if (m.download.status === 'downloading') actions.push('cancel');
  if (m.download.status === 'completed' && m.deploy !== 'deployed' && m.deploy !== 'deploying') actions.push('deploy');
  if (m.download.status === 'completed' && m.deploy !== 'deploying') actions.push('test');
  if (m.deploy === 'deployed' || m.deploy === 'deploying') actions.push('stop');
  if (m.deploy === 'deployed' || m.deploy === 'stopped') actions.push('restart');
  actions.push('delete');
  return actions;
}

interface Form {
  name: string;
  hfRepo: string;
  modelId: string;
  license: string;
  category: ModelCategory;
  weightsFormat: string;
  engine: string;
}

const emptyForm: Form = {
  name: '',
  hfRepo: '',
  modelId: '',
  license: '',
  category: 'text',
  weightsFormat: 'safetensors',
  engine: 'vLLM',
};

function checkForm(f: Form): Record<string, string | null> {
  return {
    name: f.name.trim() ? null : 'Le nom du modèle est obligatoire.',
    hfRepo: validateHfRepo(f.hfRepo),
    modelId: validateModelId(f.modelId),
    license: f.license.trim() ? null : 'La licence est obligatoire (à vérifier avant tout déploiement).',
  };
}

export default function ModelManagerPage() {
  const { data, source, loading, error, reload } = useService(listManagedModels, 'model-manager');
  const { push } = useToast();

  const [pending, setPending] = useState<{ model: ManagedModel; action: ManagerAction } | null>(null);
  const [running, setRunning] = useState(false);
  const [report, setReport] = useState<{ title: string; message: string; checks: ManagerCheck[] } | null>(null);
  const [panel, setPanel] = useState<{ kind: 'logs' | 'resources'; model: ManagedModel; logs?: ModelLogs; res?: ModelResources } | null>(null);

  const [addOpen, setAddOpen] = useState(false);
  const [form, setForm] = useState<Form>(emptyForm);
  const [errors, setErrors] = useState<Record<string, string | null>>({});
  const [verified, setVerified] = useState(false);
  const [adding, setAdding] = useState(false);

  const execute = async (model: ManagedModel, action: ManagerAction) => {
    setRunning(true);
    try {
      const result = await runManagerAction(model.id, action);
      const failedTest = action === 'test' && result.model?.lastTest?.ok === false;
      if (result.checks?.length) setReport({ title: `${actionLabels[action]} : récapitulatif`, message: result.message, checks: result.checks });
      push({
        title: `${actionLabels[action]} : ${result.message || 'demande envoyée'}`,
        description: model.name,
        variant: failedTest ? 'error' : 'success',
      });
      setPending(null);
      reload();
    } catch (e) {
      reportActionError(push, e, `${actionLabels[action]} « ${model.name} »`);
      setPending(null);
    } finally {
      setRunning(false);
    }
  };

  const request = (model: ManagedModel, action: ManagerAction) => {
    if (action === 'delete' || action === 'stop' || action === 'cancel') setPending({ model, action });
    else void execute(model, action);
  };

  const openPanel = async (model: ManagedModel, kind: 'logs' | 'resources') => {
    try {
      if (kind === 'logs') setPanel({ kind, model, logs: await getModelLogs(model.id) });
      else setPanel({ kind, model, res: await getModelResources(model.id) });
    } catch (e) {
      reportActionError(push, e, kind === 'logs' ? 'Journaux' : 'Ressources');
    }
  };

  const togglePublished = async (model: ManagedModel) => {
    try {
      await setModelPublished(model.id, !model.isPublic);
      push({ title: model.isPublic ? 'Retiré du catalogue' : 'Publié dans le catalogue', description: model.name, variant: 'success' });
      reload();
    } catch (e) {
      reportActionError(push, e, 'Publication');
    }
  };

  const set = (key: keyof Form) => (e: { target: { value: string } }) => {
    setForm((f) => ({ ...f, [key]: e.target.value }));
    setErrors((prev) => ({ ...prev, [key]: null }));
    setVerified(false);
  };

  const verifyForm = () => {
    const found = checkForm(form);
    setErrors(found);
    setVerified(!Object.values(found).some(Boolean));
  };

  const onAdd = async (event: FormEvent) => {
    event.preventDefault();
    const found = checkForm(form);
    setErrors(found);
    if (Object.values(found).some(Boolean)) return;
    setAdding(true);
    try {
      await registerManagedModel({
        name: form.name.trim(),
        hfRepo: form.hfRepo.trim(),
        modelId: form.modelId.trim(),
        license: form.license.trim(),
        category: form.category,
        weightsFormat: form.weightsFormat,
        engine: form.engine,
      });
      push({ title: 'Modèle ajouté au gestionnaire', variant: 'success' });
      setAddOpen(false);
      setForm(emptyForm);
      reload();
    } catch (e) {
      reportActionError(push, e, 'Ajout du modèle');
    } finally {
      setAdding(false);
    }
  };

  const columns: Column<ManagedModel>[] = [
    {
      key: 'name',
      header: 'Modèle',
      sortValue: (m) => m.name,
      render: (m) => (
        <div>
          <p className="font-medium text-white">{m.name}</p>
          <p className="font-mono text-xs text-slate-500">{m.hfRepo}</p>
        </div>
      ),
    },
    { key: 'modelId', header: 'Identifiant', render: (m) => <span className="font-mono text-xs">{m.modelId}</span> },
    { key: 'category', header: 'Catégorie', render: (m) => <CategoryBadge category={m.category} /> },
    { key: 'license', header: 'Licence', render: (m) => m.license },
    { key: 'weights', header: 'Poids', render: (m) => m.weightsFormat },
    { key: 'engine', header: 'Moteur', render: (m) => m.engine },
    {
      key: 'download',
      header: 'Téléchargement',
      render: (m) => (
        <div className="min-w-[130px] space-y-1.5">
          <DownloadStatusBadge status={m.download.status} />
          {m.download.status !== 'none' && <Progress value={m.download.progress} label={`Progression ${m.name}`} />}
          {m.download.status !== 'none' && <p className="text-xs text-slate-500">{m.download.progress}%</p>}
        </div>
      ),
    },
    { key: 'deploy', header: 'Déploiement', render: (m) => <DeployStatusBadge status={m.deploy} /> },
    {
      key: 'test',
      header: 'Dernier test',
      render: (m) =>
        m.lastTest ? (
          <div className="max-w-[220px] text-xs">
            <p className={m.lastTest.ok ? 'text-emerald-300' : 'text-red-300'}>
              {m.lastTest.ok ? 'Inférence réussie' : 'Échec'} · {m.lastTest.latencyMs ?? '—'} ms
            </p>
            <p className="truncate text-slate-500">{m.lastTest.ok ? m.lastTest.output : m.lastTest.error}</p>
          </div>
        ) : (
          <span className="text-xs text-slate-500">Jamais testé</span>
        ),
    },
    {
      key: 'actions',
      header: 'Actions',
      render: (m) => (
        <div className="flex flex-wrap gap-1.5">
          {availableActions(m).map((action) => (
            <Button
              key={action}
              size="sm"
              variant={action === 'delete' ? 'ghost' : 'secondary'}
              onClick={() => request(m, action)}
            >
              {actionLabels[action]}
            </Button>
          ))}
          {m.deploy === 'deployed' && (
            <Button size="sm" variant="secondary" onClick={() => togglePublished(m)}>
              {m.isPublic ? 'Retirer du catalogue' : 'Publier'}
            </Button>
          )}
          <Button size="sm" variant="ghost" onClick={() => openPanel(m, 'logs')}>Journaux</Button>
          <Button size="sm" variant="ghost" onClick={() => openPanel(m, 'resources')}>Ressources</Button>
        </div>
      ),
    },
  ];

  return (
    <div>
      <PageHeader
        title="Model Manager"
        description="Pilotage du téléchargement et du déploiement des modèles."
        source={source}
        actions={
          <Button onClick={() => setAddOpen(true)}>
            <Plus className="h-4 w-4" aria-hidden /> Ajouter un modèle
          </Button>
        }
      />

      <ResourcesPanel />

      <div className="mb-6">
        <Notice tone="info" title="Aucune opération n'est exécutée depuis le navigateur">
          Ces boutons envoient une demande au backend, seul responsable des téléchargements, des déploiements
          et de la vérification des licences. Les progressions affichées sont celles qu'il renverra.
        </Notice>
      </div>

      {loading && <Skeleton className="h-72" />}
      {error && <ErrorState message={error} onRetry={reload} />}
      {data && !error && (
        <Card>
          <DataTable
            caption="Modèles gérés"
            rows={data}
            columns={columns}
            searchText={(m) => `${m.name} ${m.hfRepo} ${m.modelId}`}
            searchPlaceholder="Rechercher un modèle…"
            pageSize={6}
            emptyTitle="Aucun modèle géré"
            emptyDescription="Ajoutez un modèle pour préparer son téléchargement."
          />
        </Card>
      )}

      <Modal
        open={Boolean(pending)}
        onClose={() => setPending(null)}
        title={pending ? `${actionLabels[pending.action]} ce modèle ?` : ''}
        description={pending?.model.name}
        footer={
          <>
            <Button variant="secondary" onClick={() => setPending(null)}>Annuler</Button>
            <Button
              variant={pending?.action === 'delete' ? 'danger' : 'primary'}
              loading={running}
              onClick={() => pending && execute(pending.model, pending.action)}
            >
              Confirmer
            </Button>
          </>
        }
      />

      <Modal
        open={Boolean(report)}
        onClose={() => setReport(null)}
        title={report?.title ?? ''}
        description={report?.message}
        footer={<Button variant="secondary" onClick={() => setReport(null)}>Fermer</Button>}
      >
        <ul className="space-y-2">
          {report?.checks.map((c) => (
            <li key={c.name} className="rounded-lg border border-ink-600 p-3 text-sm">
              <span className={c.status === 'ok' ? 'text-emerald-300' : c.status === 'warning' ? 'text-amber-300' : 'text-red-300'}>
                {c.status === 'ok' ? 'OK' : c.status === 'warning' ? 'Attention' : 'Bloquant'}
              </span>{' '}
              <span className="font-medium text-white">{c.name}</span>
              <p className="mt-0.5 text-slate-400">{c.detail}</p>
            </li>
          ))}
        </ul>
      </Modal>

      <Modal
        open={Boolean(panel)}
        onClose={() => setPanel(null)}
        title={panel ? `${panel.kind === 'logs' ? 'Journaux' : 'Ressources'} : ${panel.model.name}` : ''}
        footer={<Button variant="secondary" onClick={() => setPanel(null)}>Fermer</Button>}
      >
        {panel?.logs && (
          <div className="space-y-4 text-sm">
            <div>
              <p className="mb-1 font-medium text-white">Événements</p>
              {panel.logs.events.length === 0 && <p className="text-slate-500">Aucun événement.</p>}
              <ul className="space-y-1">
                {panel.logs.events.map((e, i) => (
                  <li key={`${e.at}-${i}`} className="text-slate-300">
                    <span className="font-mono text-xs text-slate-500">{e.at.slice(0, 19).replace('T', ' ')}</span> {e.action}
                  </li>
                ))}
              </ul>
            </div>
            <div>
              <p className="mb-1 font-medium text-white">Téléchargements</p>
              {panel.logs.downloads.length === 0 && <p className="text-slate-500">Aucun téléchargement.</p>}
              <ul className="space-y-1">
                {panel.logs.downloads.map((d, i) => (
                  <li key={`${d.startedAt}-${i}`} className="text-slate-300">
                    {d.status} · {d.progress} %{d.error ? ` · ${d.error}` : ''}
                  </li>
                ))}
              </ul>
            </div>
          </div>
        )}
        {panel?.res && (
          <div className="space-y-3 text-sm text-slate-300">
            <p className="font-medium text-white">Modèles chargés dans le moteur (mémoire réellement occupée)</p>
            {panel.res.loadedModels === null && <p className="text-slate-500">{panel.res.engineNote ?? 'Information non documentée'}</p>}
            {panel.res.loadedModels?.length === 0 && <p className="text-slate-500">Aucun modèle chargé en mémoire.</p>}
            <ul className="space-y-1">
              {panel.res.loadedModels?.map((m) => (
                <li key={m.name}>
                  {m.name} : {m.sizeBytes != null ? `${(m.sizeBytes / 1e9).toFixed(2)} Go` : '—'} au total,{' '}
                  {m.sizeVramBytes != null ? `${(m.sizeVramBytes / 1e9).toFixed(2)} Go en VRAM` : 'VRAM non indiquée'}
                </li>
              ))}
            </ul>
            <p className="font-medium text-white">Machine du backend</p>
            <p>
              RAM : {panel.res.backendHost.ramAvailableGb ?? '—'} / {panel.res.backendHost.ramTotalGb ?? '—'} Go · CPU :{' '}
              {panel.res.backendHost.cpuCores ?? '—'} cœurs · GPU : {panel.res.backendHost.gpus.join(', ') || 'aucun'}
            </p>
            <p className="text-xs text-slate-500">{panel.res.hostNote}</p>
          </div>
        )}
      </Modal>

      <Modal
        open={addOpen}
        onClose={() => setAddOpen(false)}
        title="Ajouter un modèle"
        description="Renseignez les informations du modèle source."
        footer={
          <>
            <Button variant="secondary" onClick={verifyForm}>Vérifier les informations</Button>
            <Button type="submit" form="managed-form" loading={adding}>Ajouter</Button>
          </>
        }
      >
        <form id="managed-form" onSubmit={onAdd} noValidate className="space-y-4">
          {verified && (
            <Notice tone="success">
              <span className="inline-flex items-center gap-2"><CheckCircle2 className="h-4 w-4" aria-hidden /> Le format des informations est valide. Le dépôt et la licence seront vérifiés par le backend.</span>
            </Notice>
          )}
          {Object.values(errors).some(Boolean) && (
            <Notice tone="error">
              <span className="inline-flex items-center gap-2"><XCircle className="h-4 w-4" aria-hidden /> Corrigez les champs signalés.</span>
            </Notice>
          )}
          <Field label="Nom du modèle" htmlFor="mm-name" error={errors.name}>
            <Input id="mm-name" value={form.name} onChange={set('name')} invalid={Boolean(errors.name)} />
          </Field>
          <Field label="Dépôt Hugging Face" htmlFor="mm-repo" error={errors.hfRepo} hint="Format : organisation/nom-du-modele">
            <Input id="mm-repo" value={form.hfRepo} onChange={set('hfRepo')} invalid={Boolean(errors.hfRepo)} />
          </Field>
          <Field label="Identifiant du modèle" htmlFor="mm-id" error={errors.modelId}>
            <Input id="mm-id" value={form.modelId} onChange={set('modelId')} invalid={Boolean(errors.modelId)} placeholder="dark-text-02" />
          </Field>
          <Field label="Licence" htmlFor="mm-license" error={errors.license}>
            <Input id="mm-license" value={form.license} onChange={set('license')} invalid={Boolean(errors.license)} />
          </Field>
          <div className="grid gap-4 sm:grid-cols-3">
            <Field label="Catégorie" htmlFor="mm-category">
              <Select id="mm-category" value={form.category} onChange={set('category')}>
                {(Object.keys(categoryMeta) as ModelCategory[]).map((c) => (
                  <option key={c} value={c}>{categoryMeta[c].label}</option>
                ))}
              </Select>
            </Field>
            <Field label="Format des poids" htmlFor="mm-weights">
              <Select id="mm-weights" value={form.weightsFormat} onChange={set('weightsFormat')}>
                {['safetensors', 'gguf', 'pytorch', 'onnx'].map((w) => (
                  <option key={w} value={w}>{w}</option>
                ))}
              </Select>
            </Field>
            <Field label="Moteur" htmlFor="mm-engine">
              <Select id="mm-engine" value={form.engine} onChange={set('engine')}>
                {['vLLM', 'llama.cpp', 'diffusers', 'TGI'].map((w) => (
                  <option key={w} value={w}>{w}</option>
                ))}
              </Select>
            </Field>
          </div>
        </form>
      </Modal>
    </div>
  );
}
