'use client';

import { useState, type FormEvent } from 'react';
import { CheckCircle2, Plus, XCircle } from 'lucide-react';
import { categoryMeta } from '@/config/site';
import { useService } from '@/hooks/use-service';
import { reportActionError } from '@/lib/notify';
import { validateHfRepo, validateModelId } from '@/lib/validation';
import { listManagedModels, registerManagedModel, runManagerAction } from '@/services/admin';
import type { ManagedModel, ManagerAction, ModelCategory } from '@/types';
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
  delete: 'Supprimer',
};

function availableActions(m: ManagedModel): ManagerAction[] {
  const actions: ManagerAction[] = ['verify'];
  if (m.download.status === 'none' || m.download.status === 'failed' || m.download.status === 'cancelled') actions.push('download');
  if (m.download.status === 'downloading') actions.push('cancel');
  if (m.download.status === 'completed' && m.deploy !== 'deployed' && m.deploy !== 'deploying') actions.push('deploy');
  if (m.deploy === 'deployed' || m.deploy === 'deploying') actions.push('stop');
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

  const [addOpen, setAddOpen] = useState(false);
  const [form, setForm] = useState<Form>(emptyForm);
  const [errors, setErrors] = useState<Record<string, string | null>>({});
  const [verified, setVerified] = useState(false);
  const [adding, setAdding] = useState(false);

  const execute = async (model: ManagedModel, action: ManagerAction) => {
    setRunning(true);
    try {
      await runManagerAction(model.id, action);
      push({ title: `${actionLabels[action]} : demande envoyée`, description: model.name, variant: 'success' });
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
