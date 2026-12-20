'use client';

import { useState, type FormEvent } from 'react';
import { Pencil, Plus, Trash2 } from 'lucide-react';
import { categoryMeta } from '@/config/site';
import { useService } from '@/hooks/use-service';
import { reportActionError } from '@/lib/notify';
import { validateModelId } from '@/lib/validation';
import { listAdminModels, removeAdminModel, saveAdminModel } from '@/services/admin';
import type { AdminModelRecord, ModelCategory, ModelPricing } from '@/types';
import { DeployStatusBadge } from '@/components/admin/badges';
import { CategoryBadge } from '@/components/models/category';
import { Button } from '@/components/ui/button';
import { Card } from '@/components/ui/card';
import { DataTable, type Column } from '@/components/ui/data-table';
import { Field, Input, Select, Switch, Textarea } from '@/components/ui/form';
import { Modal } from '@/components/ui/modal';
import { ErrorState, PageHeader, Skeleton } from '@/components/ui/states';
import { useToast } from '@/components/ui/toast';

interface FormValues {
  id: string;
  name: string;
  category: ModelCategory;
  sourceId: string;
  engine: string;
  description: string;
  inputPrice: string;
  outputPrice: string;
  unitPrice: string;
}

const emptyForm: FormValues = {
  id: '',
  name: '',
  category: 'text',
  sourceId: '',
  engine: '',
  description: '',
  inputPrice: '',
  outputPrice: '',
  unitPrice: '',
};

const priceError = (value: string) =>
  value.trim() !== '' && (!Number.isFinite(Number(value)) || Number(value) < 0) ? 'Valeur positive attendue.' : null;

function buildPricing(form: FormValues): ModelPricing | undefined {
  const num = (value: string) => (value.trim() === '' ? undefined : Number(value));
  const pricing: ModelPricing = { unit: 'crédits' };
  if (form.category === 'image') pricing.perImage = num(form.unitPrice);
  else if (form.category === 'video') pricing.perVideo = num(form.unitPrice);
  else {
    pricing.inputPer1kTokens = num(form.inputPrice);
    pricing.outputPer1kTokens = num(form.outputPrice);
  }
  const hasValue = Object.entries(pricing).some(([key, value]) => key !== 'unit' && value !== undefined);
  return hasValue ? pricing : undefined;
}

export default function AdminModelsPage() {
  const { data, source, loading, error, reload } = useService(listAdminModels, 'admin-models');
  const { push } = useToast();

  const [editing, setEditing] = useState<AdminModelRecord | 'new' | null>(null);
  const [form, setForm] = useState<FormValues>(emptyForm);
  const [errors, setErrors] = useState<Record<string, string | null>>({});
  const [saving, setSaving] = useState(false);
  const [toDelete, setToDelete] = useState<AdminModelRecord | null>(null);
  const [deleting, setDeleting] = useState(false);

  const openNew = () => {
    setForm(emptyForm);
    setErrors({});
    setEditing('new');
  };

  const openEdit = (model: AdminModelRecord) => {
    setForm({
      ...emptyForm,
      id: model.id,
      name: model.name,
      category: model.category,
      sourceId: model.sourceId,
      engine: model.engine,
      description: model.description,
    });
    setErrors({});
    setEditing(model);
  };

  const set = (key: keyof FormValues) => (e: { target: { value: string } }) => {
    setForm((f) => ({ ...f, [key]: e.target.value }));
    setErrors((prev) => ({ ...prev, [key]: null }));
  };

  const onSubmit = async (event: FormEvent) => {
    event.preventDefault();
    const found = {
      id: editing === 'new' ? validateModelId(form.id) : null,
      name: form.name.trim() ? null : 'Le nom est obligatoire.',
      sourceId: form.sourceId.trim() ? null : "L'identifiant du modèle source est obligatoire.",
      engine: form.engine.trim() ? null : "Le moteur d'inférence est obligatoire.",
      description: form.description.trim() ? null : 'La description est obligatoire.',
      inputPrice: priceError(form.inputPrice),
      outputPrice: priceError(form.outputPrice),
      unitPrice: priceError(form.unitPrice),
    };
    setErrors(found);
    if (Object.values(found).some(Boolean)) return;

    setSaving(true);
    try {
      await saveAdminModel({
        id: form.id.trim(),
        name: form.name.trim(),
        category: form.category,
        sourceId: form.sourceId.trim(),
        engine: form.engine.trim(),
        description: form.description.trim(),
        pricing: buildPricing(form),
      });
      push({ title: 'Modèle enregistré', variant: 'success' });
      setEditing(null);
      reload();
    } catch (e) {
      reportActionError(push, e, 'Enregistrement du modèle');
    } finally {
      setSaving(false);
    }
  };

  const toggle = async (model: AdminModelRecord, enabled: boolean) => {
    try {
      await saveAdminModel({ id: model.id, enabled });
      reload();
    } catch (e) {
      reportActionError(push, e, enabled ? 'Activation du modèle' : 'Désactivation du modèle');
    }
  };

  const onDelete = async () => {
    if (!toDelete) return;
    setDeleting(true);
    try {
      await removeAdminModel(toDelete.id);
      push({ title: 'Modèle supprimé', variant: 'success' });
      setToDelete(null);
      reload();
    } catch (e) {
      reportActionError(push, e, 'Suppression du modèle');
    } finally {
      setDeleting(false);
    }
  };

  const unitLabel = form.category === 'image' ? 'Prix par image' : form.category === 'video' ? 'Prix par vidéo' : null;

  const columns: Column<AdminModelRecord>[] = [
    {
      key: 'name',
      header: 'Modèle',
      sortValue: (m) => m.name,
      render: (m) => (
        <div>
          <p className="font-medium text-white">{m.name}</p>
          <p className="font-mono text-xs text-slate-500">{m.id}</p>
        </div>
      ),
    },
    { key: 'category', header: 'Catégorie', render: (m) => <CategoryBadge category={m.category} /> },
    { key: 'source', header: 'Modèle source', render: (m) => <span className="font-mono text-xs">{m.sourceId}</span> },
    { key: 'engine', header: 'Moteur', render: (m) => m.engine },
    { key: 'deploy', header: 'Déploiement', render: (m) => <DeployStatusBadge status={m.deploy} /> },
    {
      key: 'enabled',
      header: 'Activé',
      render: (m) => (
        <Switch id={`enabled-${m.id}`} label={`Activer ${m.name}`} checked={m.enabled} onChange={(v) => toggle(m, v)} />
      ),
    },
    {
      key: 'actions',
      header: 'Actions',
      render: (m) => (
        <div className="flex gap-2">
          <Button variant="secondary" size="sm" onClick={() => openEdit(m)} aria-label={`Modifier ${m.name}`}>
            <Pencil className="h-3.5 w-3.5" />
          </Button>
          <Button variant="secondary" size="sm" onClick={() => setToDelete(m)} aria-label={`Supprimer ${m.name}`}>
            <Trash2 className="h-3.5 w-3.5" />
          </Button>
        </div>
      ),
    },
  ];

  return (
    <div>
      <PageHeader
        title="AI Models"
        description="Catalogue des modèles proposés aux clients."
        source={source}
        actions={
          <Button onClick={openNew}>
            <Plus className="h-4 w-4" aria-hidden /> Ajouter un modèle
          </Button>
        }
      />
      {loading && <Skeleton className="h-72" />}
      {error && <ErrorState message={error} onRetry={reload} />}
      {data && !error && (
        <Card>
          <DataTable
            caption="Modèles du catalogue"
            rows={data}
            columns={columns}
            searchText={(m) => `${m.name} ${m.id} ${m.sourceId}`}
            searchPlaceholder="Rechercher un modèle…"
            filters={[
              {
                label: 'Catégorie',
                options: (Object.keys(categoryMeta) as ModelCategory[]).map((c) => ({ value: c, label: categoryMeta[c].label })),
                match: (m, v) => m.category === v,
              },
            ]}
            pageSize={8}
          />
        </Card>
      )}

      <Modal
        open={editing !== null}
        onClose={() => setEditing(null)}
        title={editing === 'new' ? 'Ajouter un modèle' : 'Modifier le modèle'}
        footer={
          <>
            <Button variant="secondary" onClick={() => setEditing(null)}>Annuler</Button>
            <Button type="submit" form="model-form" loading={saving}>Enregistrer</Button>
          </>
        }
      >
        <form id="model-form" onSubmit={onSubmit} noValidate className="space-y-4">
          <Field label="Nom" htmlFor="m-name" error={errors.name}>
            <Input id="m-name" value={form.name} onChange={set('name')} invalid={Boolean(errors.name)} />
          </Field>
          <Field label="Identifiant du modèle" htmlFor="m-id" error={errors.id} hint="Utilisé dans le champ « model » de l'API.">
            <Input id="m-id" value={form.id} onChange={set('id')} disabled={editing !== 'new'} invalid={Boolean(errors.id)} placeholder="dark-text-02" />
          </Field>
          <Field label="Catégorie" htmlFor="m-category">
            <Select id="m-category" value={form.category} onChange={set('category')}>
              {(Object.keys(categoryMeta) as ModelCategory[]).map((c) => (
                <option key={c} value={c}>{categoryMeta[c].label}</option>
              ))}
            </Select>
          </Field>
          <Field label="Identifiant du modèle source" htmlFor="m-source" error={errors.sourceId}>
            <Input id="m-source" value={form.sourceId} onChange={set('sourceId')} invalid={Boolean(errors.sourceId)} />
          </Field>
          <Field label="Moteur d'inférence" htmlFor="m-engine" error={errors.engine}>
            <Input id="m-engine" value={form.engine} onChange={set('engine')} invalid={Boolean(errors.engine)} />
          </Field>
          <Field label="Description" htmlFor="m-desc" error={errors.description}>
            <Textarea id="m-desc" rows={3} value={form.description} onChange={set('description')} invalid={Boolean(errors.description)} />
          </Field>
          <div className="grid gap-4 sm:grid-cols-2">
            {unitLabel ? (
              <Field label={`${unitLabel} (crédits)`} htmlFor="m-unit" error={errors.unitPrice}>
                <Input id="m-unit" inputMode="decimal" value={form.unitPrice} onChange={set('unitPrice')} invalid={Boolean(errors.unitPrice)} />
              </Field>
            ) : (
              <>
                <Field label="Prix entrée / 1k tokens" htmlFor="m-in" error={errors.inputPrice}>
                  <Input id="m-in" inputMode="decimal" value={form.inputPrice} onChange={set('inputPrice')} invalid={Boolean(errors.inputPrice)} />
                </Field>
                <Field label="Prix sortie / 1k tokens" htmlFor="m-out" error={errors.outputPrice}>
                  <Input id="m-out" inputMode="decimal" value={form.outputPrice} onChange={set('outputPrice')} invalid={Boolean(errors.outputPrice)} />
                </Field>
              </>
            )}
          </div>
        </form>
      </Modal>

      <Modal
        open={Boolean(toDelete)}
        onClose={() => setToDelete(null)}
        title="Supprimer ce modèle ?"
        description={toDelete ? `${toDelete.name} (${toDelete.id}) sera retiré du catalogue.` : undefined}
        footer={
          <>
            <Button variant="secondary" onClick={() => setToDelete(null)}>Annuler</Button>
            <Button variant="danger" loading={deleting} onClick={onDelete}>Supprimer</Button>
          </>
        }
      />
    </div>
  );
}
