'use client';

import { useState, type FormEvent } from 'react';
import { Copy, Eye, EyeOff, KeyRound, Plus, ShieldOff } from 'lucide-react';
import { useService } from '@/hooks/use-service';
import { copyToClipboard } from '@/hooks/use-copy';
import { reportActionError } from '@/lib/notify';
import { formatDateTime, maskSecret } from '@/lib/utils';
import { createKey, listKeys, revokeKey } from '@/services/keys';
import type { ApiKey } from '@/types';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card } from '@/components/ui/card';
import { DataTable, type Column } from '@/components/ui/data-table';
import { Field, Input } from '@/components/ui/form';
import { Modal } from '@/components/ui/modal';
import { ErrorState, Notice, PageHeader, Skeleton } from '@/components/ui/states';
import { useToast } from '@/components/ui/toast';

export default function ApiKeysPage() {
  const { data, source, loading, error, reload, setData } = useService(listKeys, 'keys');
  const { push } = useToast();

  const [createOpen, setCreateOpen] = useState(false);
  const [name, setName] = useState('');
  const [nameError, setNameError] = useState<string | null>(null);
  const [creating, setCreating] = useState(false);
  const [created, setCreated] = useState<ApiKey | null>(null);
  const [toRevoke, setToRevoke] = useState<ApiKey | null>(null);
  const [revoking, setRevoking] = useState(false);
  const [revealed, setRevealed] = useState<Set<string>>(new Set());

  const toggleReveal = (id: string) =>
    setRevealed((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });

  const copyKey = async (key: ApiKey) => {
    if (!key.secret) {
      push({
        title: 'Copie impossible',
        description: "Le secret complet n'est affiché qu'à la création : seule la clé nouvellement créée peut être copiée.",
        variant: 'info',
      });
      return;
    }
    const ok = await copyToClipboard(key.secret);
    push(ok ? { title: 'Clé copiée', variant: 'success' } : { title: 'Copie impossible', variant: 'error' });
  };

  const onCreate = async (event: FormEvent) => {
    event.preventDefault();
    const trimmed = name.trim();
    if (trimmed.length < 3) {
      setNameError('Le nom doit contenir au moins 3 caractères.');
      return;
    }
    setCreating(true);
    try {
      const result = await createKey(trimmed);
      setData((prev) => [result.data, ...prev]);
      setCreateOpen(false);
      setName('');
      setNameError(null);
      setCreated(result.data);
    } catch (e) {
      reportActionError(push, e, 'Création de la clé');
    } finally {
      setCreating(false);
    }
  };

  const onRevoke = async () => {
    if (!toRevoke) return;
    setRevoking(true);
    try {
      await revokeKey(toRevoke.id);
      const id = toRevoke.id;
      setData((prev) => prev.map((k) => (k.id === id ? { ...k, status: 'revoked' as const } : k)));
      push({ title: 'Clé révoquée', description: toRevoke.name, variant: 'success' });
      setToRevoke(null);
    } catch (e) {
      reportActionError(push, e, 'Révocation de la clé');
    } finally {
      setRevoking(false);
    }
  };

  const columns: Column<ApiKey>[] = [
    {
      key: 'name',
      header: 'Nom',
      sortValue: (k) => k.name,
      render: (k) => (
        <div className="flex flex-wrap items-center gap-2">
          <span className="font-medium text-white">{k.name}</span>
          {k.isDemo && <Badge tone="amber">Démo</Badge>}
        </div>
      ),
    },
    {
      key: 'key',
      header: 'Clé',
      render: (k) => (
        <div className="flex items-center gap-2">
          <code className="font-mono text-xs text-slate-300">
            {revealed.has(k.id) && k.secret ? k.secret : maskSecret(k.prefix)}
          </code>
          {k.secret && (
            <button
              type="button"
              onClick={() => toggleReveal(k.id)}
              aria-label={revealed.has(k.id) ? 'Masquer la clé' : 'Afficher la clé'}
              className="text-slate-400 hover:text-white"
            >
              {revealed.has(k.id) ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
            </button>
          )}
        </div>
      ),
    },
    { key: 'created', header: 'Créée le', render: (k) => formatDateTime(k.createdAt), sortValue: (k) => k.createdAt },
    {
      key: 'lastUsed',
      header: 'Dernière utilisation',
      render: (k) => (k.lastUsedAt ? formatDateTime(k.lastUsedAt) : 'Jamais'),
    },
    {
      key: 'status',
      header: 'Statut',
      render: (k) => (k.status === 'active' ? <Badge tone="green">Active</Badge> : <Badge tone="red">Révoquée</Badge>),
    },
    {
      key: 'actions',
      header: 'Actions',
      render: (k) => (
        <div className="flex gap-2">
          <Button variant="secondary" size="sm" onClick={() => copyKey(k)} aria-label={`Copier la clé ${k.name}`}>
            <Copy className="h-3.5 w-3.5" />
          </Button>
          <Button
            variant="secondary"
            size="sm"
            disabled={k.status === 'revoked'}
            onClick={() => setToRevoke(k)}
            aria-label={`Révoquer la clé ${k.name}`}
          >
            <ShieldOff className="h-3.5 w-3.5" /> Révoquer
          </Button>
        </div>
      ),
    },
  ];

  return (
    <div>
      <PageHeader
        title="API Keys"
        description="Créez des clés par projet et révoquez-les à tout moment. Ne partagez jamais une clé."
        source={source}
        actions={
          <Button onClick={() => setCreateOpen(true)}>
            <Plus className="h-4 w-4" aria-hidden /> Nouvelle API Key
          </Button>
        }
      />

      {loading && <Skeleton className="h-64" />}
      {error && <ErrorState message={error} onRetry={reload} />}
      {!loading && !error && data && (
        <Card>
          <DataTable
            caption="Clés API"
            rows={data}
            columns={columns}
            searchText={(k) => k.name}
            searchPlaceholder="Rechercher une clé…"
            filters={[
              {
                label: 'Statut',
                options: [
                  { value: 'active', label: 'Active' },
                  { value: 'revoked', label: 'Révoquée' },
                ],
                match: (k, value) => k.status === value,
              },
            ]}
            emptyTitle="Aucune API Key"
            emptyDescription="Créez votre première clé pour appeler l'API."
          />
        </Card>
      )}

      <Modal
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        title="Nouvelle API Key"
        description="Donnez un nom à la clé pour l'identifier (ex. nom du projet)."
        footer={
          <>
            <Button variant="secondary" onClick={() => setCreateOpen(false)}>
              Annuler
            </Button>
            <Button type="submit" form="create-key-form" loading={creating}>
              Créer la clé
            </Button>
          </>
        }
      >
        <form id="create-key-form" onSubmit={onCreate} noValidate>
          <Field label="Nom de la clé" htmlFor="key-name" error={nameError}>
            <Input
              id="key-name"
              value={name}
              onChange={(e) => {
                setName(e.target.value);
                setNameError(null);
              }}
              invalid={Boolean(nameError)}
              autoFocus
            />
          </Field>
        </form>
      </Modal>

      <Modal
        open={Boolean(created)}
        onClose={() => setCreated(null)}
        title="Clé créée"
        footer={<Button onClick={() => setCreated(null)}>J'ai copié ma clé</Button>}
      >
        {created && (
          <div className="space-y-4">
            <Notice tone="warning" title="Copiez cette clé maintenant">
              Pour des raisons de sécurité, le secret complet ne sera plus affiché ensuite.
            </Notice>
            {created.isDemo && (
              <Notice tone="info" title="Clé de démonstration">
                Cette clé est un exemple visuel : elle n'est pas valide et n'ouvre aucun accès à l'API.
              </Notice>
            )}
            <div className="flex items-center gap-2 rounded-lg border border-ink-600 bg-ink-900 p-3">
              <KeyRound className="h-4 w-4 shrink-0 text-blue-400" aria-hidden />
              <code className="min-w-0 flex-1 break-all font-mono text-xs text-slate-200">{created.secret}</code>
              <Button
                variant="secondary"
                size="sm"
                onClick={() => created.secret && copyKey(created)}
                aria-label="Copier la clé"
              >
                <Copy className="h-3.5 w-3.5" />
              </Button>
            </div>
          </div>
        )}
      </Modal>

      <Modal
        open={Boolean(toRevoke)}
        onClose={() => setToRevoke(null)}
        title="Révoquer cette clé ?"
        description="Cette action est irréversible : les applications qui utilisent cette clé cesseront de fonctionner."
        footer={
          <>
            <Button variant="secondary" onClick={() => setToRevoke(null)}>
              Annuler
            </Button>
            <Button variant="danger" loading={revoking} onClick={onRevoke}>
              Révoquer la clé
            </Button>
          </>
        }
      >
        {toRevoke && <p className="text-sm text-slate-300">Clé : <strong className="text-white">{toRevoke.name}</strong></p>}
      </Modal>
    </div>
  );
}
