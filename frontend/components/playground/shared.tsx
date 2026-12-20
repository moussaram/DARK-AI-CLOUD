'use client';

import { Check, Circle, Loader2, XCircle } from 'lucide-react';
import type { AIModel } from '@/types';
import { Field, Select } from '@/components/ui/form';
import { Notice } from '@/components/ui/states';
import { StatusBadge } from '@/components/models/category';
import { cn } from '@/lib/utils';

export function ModelPicker({
  id,
  models,
  value,
  onChange,
}: {
  id: string;
  models: AIModel[];
  value: string;
  onChange: (id: string) => void;
}) {
  const selected = models.find((m) => m.id === value);
  return (
    <Field label="Modèle" htmlFor={id}>
      <Select id={id} value={value} onChange={(e) => onChange(e.target.value)}>
        {models.map((model) => (
          <option key={model.id} value={model.id}>
            {model.name}
          </option>
        ))}
      </Select>
      {selected && (
        <div className="mt-2">
          <StatusBadge status={selected.status} />
        </div>
      )}
    </Field>
  );
}

export function RequestPreview({ payload }: { payload: unknown }) {
  return (
    <details className="rounded-lg border border-ink-600 bg-ink-900">
      <summary className="cursor-pointer px-4 py-2.5 text-sm text-slate-300 hover:text-white">
        Requête qui sera envoyée
      </summary>
      <pre className="overflow-x-auto border-t border-ink-600 p-4 font-mono text-xs leading-relaxed text-slate-300">
        {JSON.stringify(payload, null, 2)}
      </pre>
    </details>
  );
}

export function UnavailableNotice() {
  return (
    <Notice tone="warning" title="Backend non connecté">
      Aucune génération n'a été effectuée : ceci n'est pas un résultat. Le bouton sera opérationnel dès que le
      backend et le modèle seront déployés.
    </Notice>
  );
}

export type StepState = 'pending' | 'active' | 'done' | 'error';

export function Stepper({ steps }: { steps: { label: string; state: StepState }[] }) {
  return (
    <ol className="space-y-2.5" aria-label="Suivi de la génération">
      {steps.map((step) => (
        <li key={step.label} className="flex items-center gap-3 text-sm">
          {step.state === 'done' && <Check className="h-4 w-4 text-emerald-400" aria-hidden />}
          {step.state === 'active' && <Loader2 className="h-4 w-4 animate-spin text-blue-400" aria-hidden />}
          {step.state === 'pending' && <Circle className="h-4 w-4 text-slate-600" aria-hidden />}
          {step.state === 'error' && <XCircle className="h-4 w-4 text-red-400" aria-hidden />}
          <span
            className={cn(
              step.state === 'pending' ? 'text-slate-500' : 'text-slate-200',
              step.state === 'error' && 'text-red-300',
            )}
          >
            {step.label}
          </span>
        </li>
      ))}
    </ol>
  );
}
