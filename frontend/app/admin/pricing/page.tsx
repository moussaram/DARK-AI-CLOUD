'use client';

import { useState } from 'react';
import { Save } from 'lucide-react';
import { formatPricingSummary } from '@/config/pricing';
import { useService } from '@/hooks/use-service';
import { reportActionError } from '@/lib/notify';
import { listPricingEntries, savePricing } from '@/services/admin';
import type { ModelPricing, PricingEntry } from '@/types';
import { CategoryBadge } from '@/components/models/category';
import { Button } from '@/components/ui/button';
import { Card, CardBody, CardHeader } from '@/components/ui/card';
import { DataTable, type Column } from '@/components/ui/data-table';
import { Field, Input } from '@/components/ui/form';
import { Modal } from '@/components/ui/modal';
import { ErrorState, Notice, PageHeader, Skeleton } from '@/components/ui/states';
import { useToast } from '@/components/ui/toast';

type Fields = {
  inputPer1kTokens: string;
  outputPer1kTokens: string;
  perImage: string;
  perVideo: string;
};

const emptyFields: Fields = { inputPer1kTokens: '', outputPer1kTokens: '', perImage: '', perVideo: '' };

const fieldLabels: Record<keyof Fields, string> = {
  inputPer1kTokens: 'Prix des tokens en entrée (par 1k)',
  outputPer1kTokens: 'Prix des tokens en sortie (par 1k)',
  perImage: "Prix par image",
  perVideo: 'Prix par génération vidéo',
};

function invalid(value: string): boolean {
  return value.trim() !== '' && (!Number.isFinite(Number(value)) || Number(value) < 0);
}

function toPricing(fields: Fields): ModelPricing | null {
  const num = (v: string) => (v.trim() === '' ? undefined : Number(v));
  const pricing: ModelPricing = {
    unit: 'crédits',
    inputPer1kTokens: num(fields.inputPer1kTokens),
    outputPer1kTokens: num(fields.outputPer1kTokens),
    perImage: num(fields.perImage),
    perVideo: num(fields.perVideo),
  };
  const any = [pricing.inputPer1kTokens, pricing.outputPer1kTokens, pricing.perImage, pricing.perVideo].some(
    (v) => v !== undefined,
  );
  return any ? pricing : null;
}

function fromPricing(p: ModelPricing | null): Fields {
  if (!p) return emptyFields;
  return {
    inputPer1kTokens: p.inputPer1kTokens?.toString() ?? '',
    outputPer1kTokens: p.outputPer1kTokens?.toString() ?? '',
    perImage: p.perImage?.toString() ?? '',
    perVideo: p.perVideo?.toString() ?? '',
  };
}

function NumberFields({ fields, onChange, prefix }: { fields: Fields; onChange: (f: Fields) => void; prefix: string }) {
  return (
    <div className="grid gap-4 sm:grid-cols-2">
      {(Object.keys(fieldLabels) as (keyof Fields)[]).map((key) => (
        <Field
          key={key}
          label={`${fieldLabels[key]} (crédits)`}
          htmlFor={`${prefix}-${key}`}
          error={invalid(fields[key]) ? 'Valeur positive attendue.' : null}
        >
          <Input
            id={`${prefix}-${key}`}
            inputMode="decimal"
            value={fields[key]}
            onChange={(e) => onChange({ ...fields, [key]: e.target.value })}
            invalid={invalid(fields[key])}
          />
        </Field>
      ))}
    </div>
  );
}

export default function AdminPricingPage() {
  const { data, source, loading, error, reload } = useService(listPricingEntries, 'admin-pricing');
  const { push } = useToast();

  const [defaults, setDefaults] = useState<Fields>(emptyFields);
  const [limits, setLimits] = useState({ perMinute: '', dailyCap: '' });
  const [drafts, setDrafts] = useState<Record<string, ModelPricing | null>>({});
  const [editing, setEditing] = useState<PricingEntry | null>(null);
  const [editFields, setEditFields] = useState<Fields>(emptyFields);
  const [saving, setSaving] = useState(false);

  const current = (entry: PricingEntry): ModelPricing | null =>
    entry.modelId in drafts ? drafts[entry.modelId] : entry.pricing;

  const openEdit = (entry: PricingEntry) => {
    setEditFields(fromPricing(current(entry)));
    setEditing(entry);
  };

  const applyEdit = () => {
    if (!editing) return;
    if (Object.values(editFields).some(invalid)) return;
    setDrafts((d) => ({ ...d, [editing.modelId]: toPricing(editFields) }));
    setEditing(null);
  };

  const hasInvalid = Object.values(defaults).some(invalid) || invalid(limits.perMinute) || invalid(limits.dailyCap);

  const onSave = async () => {
    if (hasInvalid) {
      push({ title: 'Valeurs invalides', description: 'Corrigez les champs signalés avant d\'enregistrer.', variant: 'error' });
      return;
    }
    setSaving(true);
    try {
      await savePricing({ defaults: toPricing(defaults), limits, models: drafts });
      push({ title: 'Grille tarifaire enregistrée', variant: 'success' });
      setDrafts({});
      reload();
    } catch (e) {
      reportActionError(push, e, 'Enregistrement de la tarification');
    } finally {
      setSaving(false);
    }
  };

  const columns: Column<PricingEntry>[] = [
    {
      key: 'model',
      header: 'Modèle',
      sortValue: (e) => e.modelName,
      render: (e) => (
        <div>
          <p className="font-medium text-white">{e.modelName}</p>
          <p className="font-mono text-xs text-slate-500">{e.modelId}</p>
        </div>
      ),
    },
    { key: 'category', header: 'Catégorie', render: (e) => <CategoryBadge category={e.category} /> },
    {
      key: 'pricing',
      header: 'Tarif',
      render: (e) => {
        const lines = formatPricingSummary(current(e));
        return lines.length ? <span className="text-slate-300">{lines.join(' · ')}</span> : <span className="text-slate-500">Non configuré</span>;
      },
    },
    {
      key: 'state',
      header: 'Modification',
      render: (e) => (e.modelId in drafts ? <span className="text-xs text-amber-300">Non enregistrée</span> : '—'),
    },
    {
      key: 'actions',
      header: 'Actions',
      render: (e) => (
        <Button variant="secondary" size="sm" onClick={() => openEdit(e)}>
          Modifier
        </Button>
      ),
    },
  ];

  return (
    <div>
      <PageHeader
        title="Pricing"
        description="Configuration des tarifs et des limites d'utilisation."
        source={source}
        actions={
          <Button onClick={onSave} loading={saving}>
            <Save className="h-4 w-4" aria-hidden /> Enregistrer la grille
          </Button>
        }
      />
      <div className="mb-6">
        <Notice tone="info">
          Les tarifs saisis ici ne sont appliqués que lorsque le backend les enregistre. Tant qu'un modèle n'a
          pas de tarif, aucun prix n'est affiché aux clients.
        </Notice>
      </div>

      <div className="space-y-6">
        <Card>
          <CardHeader title="Tarifs par défaut" description="Appliqués aux modèles sans tarif spécifique." />
          <CardBody>
            <NumberFields fields={defaults} onChange={setDefaults} prefix="def" />
          </CardBody>
        </Card>

        <Card>
          <CardHeader title="Limites d'utilisation" />
          <CardBody>
            <div className="grid gap-4 sm:grid-cols-2">
              <Field label="Requêtes par minute et par clé" htmlFor="lim-min" error={invalid(limits.perMinute) ? 'Valeur positive attendue.' : null}>
                <Input id="lim-min" inputMode="numeric" value={limits.perMinute} onChange={(e) => setLimits({ ...limits, perMinute: e.target.value })} invalid={invalid(limits.perMinute)} />
              </Field>
              <Field label="Plafond de dépense quotidien (crédits)" htmlFor="lim-day" error={invalid(limits.dailyCap) ? 'Valeur positive attendue.' : null}>
                <Input id="lim-day" inputMode="numeric" value={limits.dailyCap} onChange={(e) => setLimits({ ...limits, dailyCap: e.target.value })} invalid={invalid(limits.dailyCap)} />
              </Field>
            </div>
          </CardBody>
        </Card>

        <Card>
          <CardHeader title="Tarifs spécifiques à chaque modèle" />
          {loading ? (
            <CardBody><Skeleton className="h-48" /></CardBody>
          ) : error ? (
            <CardBody><ErrorState message={error} onRetry={reload} /></CardBody>
          ) : (
            <DataTable
              caption="Tarifs par modèle"
              rows={(data ?? []).map((e) => ({ ...e, id: e.modelId }))}
              columns={columns as unknown as Column<PricingEntry & { id: string }>[]}
              pageSize={8}
            />
          )}
        </Card>
      </div>

      <Modal
        open={Boolean(editing)}
        onClose={() => setEditing(null)}
        title={editing ? `Tarifs — ${editing.modelName}` : ''}
        description="Laissez un champ vide s'il ne s'applique pas à ce modèle."
        footer={
          <>
            <Button variant="secondary" onClick={() => setEditing(null)}>Annuler</Button>
            <Button onClick={applyEdit} disabled={Object.values(editFields).some(invalid)}>Appliquer</Button>
          </>
        }
      >
        <NumberFields fields={editFields} onChange={setEditFields} prefix="edit" />
      </Modal>
    </div>
  );
}
