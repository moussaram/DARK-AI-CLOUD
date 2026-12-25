'use client';

import { useMemo, useState } from 'react';
import { Search } from 'lucide-react';
import { categoryMeta } from '@/config/site';
import type { LabModel, ModelCategory } from '@/types';
import { CategoryBadge } from '@/components/models/category';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Input, Select } from '@/components/ui/form';
import { Modal } from '@/components/ui/modal';

export function ModelPicker({
  open, onClose, models, selected, onSelect, categories,
}: {
  open: boolean;
  onClose: () => void;
  models: LabModel[];
  selected: string;
  onSelect: (id: string) => void;
  categories: ModelCategory[];
}) {
  const [query, setQuery] = useState('');
  const [category, setCategory] = useState('');
  const [focus, setFocus] = useState<string | null>(null);

  const shown = useMemo(
    () => models.filter((m) => categories.includes(m.category) && (!category || m.category === category) &&
      `${m.name} ${m.id}`.toLowerCase().includes(query.trim().toLowerCase())),
    [models, categories, category, query],
  );
  const detail = models.find((m) => m.id === (focus ?? selected)) ?? shown[0];

  return (
    <Modal open={open} onClose={onClose} title="Choisir un modèle"
      description="Seuls les modèles réellement disponibles peuvent être sélectionnés ; les autres indiquent leur raison."
      footer={<Button variant="secondary" onClick={onClose}>Fermer</Button>}>
      <div className="grid gap-4 md:grid-cols-[1fr_1fr]">
        <div className="min-w-0 space-y-3">
          <div className="flex gap-2">
            <div className="relative flex-1">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" aria-hidden />
              <Input aria-label="Rechercher un modèle" placeholder="Rechercher…" className="pl-9" value={query}
                onChange={(e) => setQuery(e.target.value)} />
            </div>
            <Select aria-label="Catégorie" className="w-32" value={category} onChange={(e) => setCategory(e.target.value)}>
              <option value="">Toutes</option>
              {categories.map((c) => <option key={c} value={c}>{categoryMeta[c].label}</option>)}
            </Select>
          </div>
          <ul className="max-h-72 space-y-1 overflow-y-auto pr-1">
            {shown.length === 0 && <li className="p-3 text-sm text-slate-400">Aucun modèle ne correspond.</li>}
            {shown.map((m) => (
              <li key={m.id}>
                <button type="button" onClick={() => setFocus(m.id)}
                  className={`flex w-full items-center justify-between gap-2 rounded-lg border px-3 py-2 text-left text-sm transition ${
                    m.id === detail?.id ? 'border-blue-500/60 bg-blue-500/10' : 'border-ink-600 hover:bg-ink-700'}`}>
                  <span className="min-w-0 truncate text-slate-100">{m.name}</span>
                  <Badge tone={m.usable ? 'green' : 'neutral'}>{m.usable ? 'Disponible' : 'Indisponible'}</Badge>
                </button>
              </li>
            ))}
          </ul>
        </div>
        <div className="min-w-0 rounded-lg border border-ink-600 p-3 text-sm">
          {!detail ? <p className="text-slate-400">Sélectionnez un modèle pour voir ses détails.</p> : (
            <div className="space-y-2">
              <div className="flex flex-wrap items-center gap-2"><h3 className="font-semibold text-white">{detail.name}</h3><CategoryBadge category={detail.category} /></div>
              <p className="text-slate-300">{detail.description || 'Description non renseignée.'}</p>
              <p className="text-xs text-slate-400">Fournisseur : {detail.provider ? detail.provider.name : 'Aucun fournisseur utilisable'}</p>
              <p className="text-xs text-slate-400">Capacités : {detail.capabilities.length ? detail.capabilities.join(', ') : 'Information non documentée'}</p>
              <p className="text-xs text-slate-400">
                Dernier test réel : {detail.lastTestOk === null ? 'jamais testé' : detail.lastTestOk ? 'réussi' : 'échoué'}
              </p>
              {detail.unavailableReason && <p className="text-xs text-amber-300">{detail.unavailableReason}</p>}
              <Button size="sm" disabled={!detail.usable} onClick={() => { onSelect(detail.id); onClose(); }}>
                {detail.id === selected ? 'Modèle sélectionné' : 'Utiliser ce modèle'}
              </Button>
            </div>
          )}
        </div>
      </div>
    </Modal>
  );
}
