'use client';

import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Eraser, History, Info, MessageSquarePlus, Send, Square, Trash2 } from 'lucide-react';
import { categoryMeta } from '@/config/site';
import { formatPricingSummary } from '@/config/pricing';
import { useService } from '@/hooks/use-service';
import { RequestAbortedError, errorMessage } from '@/services/api';
import {
  clearConversation, createConversation, deleteConversation, getConversation, listConversations, listHistory,
  listLabModels, sendLabMessage,
} from '@/services/lab';
import type { AIModel, LabConversation, LabMessage, LabModel, ModelCategory } from '@/types';
import { ImagePlayground } from '@/components/playground/image-playground';
import { VideoPlayground } from '@/components/playground/video-playground';
import { Badge } from '@/components/ui/badge';
import { Button } from '@/components/ui/button';
import { Card } from '@/components/ui/card';
import { Field, Input, Select, Textarea } from '@/components/ui/form';
import { Segmented } from '@/components/ui/segmented';
import { EmptyState, ErrorState, Notice, PageHeader, Skeleton } from '@/components/ui/states';
import { useToast } from '@/components/ui/toast';
import { MessageContent } from './message-content';
import { ModelPicker } from './model-picker';

type Mode = 'chat' | 'image' | 'video' | 'audio';
const LANGS = ['français', 'anglais', 'espagnol', 'allemand', 'portugais', 'italien', 'arabe', 'chinois', 'japonais'];
const modes: { value: Mode; label: string }[] = [
  { value: 'chat', label: 'Texte & code' }, { value: 'image', label: 'Image' },
  { value: 'video', label: 'Vidéo' }, { value: 'audio', label: 'Audio' },
];

const credits = (micro: number | null) => (micro === null ? null : (micro / 1_000_000).toLocaleString('fr-FR', { maximumFractionDigits: 6 }));

// Adaptateur : les lecteurs image/vidéo existants attendent un AIModel ; seuls les modèles réellement utilisables y passent.
const asAIModel = (m: LabModel): AIModel => ({
  id: m.id, name: m.name, category: m.category, description: m.description, capabilities: m.capabilities,
  status: 'available', features: [], useCases: [], tech: [], pricing: m.pricing,
});

function Meta({ m }: { m: LabMessage }) {
  const parts = [
    m.model && `Modèle : ${m.model}`,
    `Fournisseur : ${m.provider ?? 'moteur par défaut'}`,
    m.durationMs !== null && `${(m.durationMs / 1000).toFixed(1)} s`,
    m.promptTokens !== null && m.completionTokens !== null && `${m.promptTokens} → ${m.completionTokens} tokens${m.usageEstimated ? ' (estimés)' : ''}`,
    credits(m.costMicro) !== null && `${credits(m.costMicro)} crédits`,
  ].filter(Boolean);
  return <p className="mt-2 text-xs text-slate-500">{parts.join(' · ')}</p>;
}

export function Lab({ initialModel }: { initialModel?: string }) {
  const { data: models, loading, error, reload } = useService(listLabModels, 'lab-models');
  const convs = useService(listConversations, 'lab-convs');
  const hist = useService(listHistory, 'lab-history');
  const { push } = useToast();

  const [mode, setMode] = useState<Mode>('chat');
  const [modelId, setModelId] = useState('');
  const [pickerOpen, setPickerOpen] = useState(false);
  const [active, setActive] = useState<LabConversation | null>(null);
  const [messages, setMessages] = useState<LabMessage[]>([]);
  const [pendingText, setPendingText] = useState<string | null>(null);
  const [sending, setSending] = useState(false);
  const [lastError, setLastError] = useState<string | null>(null);
  const [text, setText] = useState('');
  const [task, setTask] = useState('chat');
  const [language, setLanguage] = useState('anglais');
  const [temperature, setTemperature] = useState(0.7);
  const [maxTokens, setMaxTokens] = useState('');
  const [side, setSide] = useState<'none' | 'convs' | 'info' | 'history'>('none');
  const abort = useRef<AbortController | null>(null);
  const applied = useRef(false);
  const bottom = useRef<HTMLDivElement | null>(null);

  const chatModels = useMemo(() => (models ?? []).filter((m) => m.category === 'text' || m.category === 'code'), [models]);
  const model = (models ?? []).find((m) => m.id === modelId) ?? null;
  const tasks = useMemo(() => model?.tasks ?? [], [model]);
  const needsLang = tasks.find((t) => t.key === task)?.needsLanguage ?? false;

  // Présélection ?model=… (bouton « Tester ce modèle »), sinon premier modèle utilisable.
  useEffect(() => {
    if (!models || applied.current) return;
    applied.current = true;
    const wanted = models.find((m) => m.id === initialModel);
    const first = models.find((m) => m.usable && (m.category === 'text' || m.category === 'code'));
    const pick = wanted ?? first;
    if (wanted) setMode(wanted.category === 'image' ? 'image' : wanted.category === 'video' ? 'video' : 'chat');
    if (pick) setModelId(pick.id);
  }, [models, initialModel]);

  useEffect(() => {
    if (model && !tasks.some((t) => t.key === task)) setTask('chat');
  }, [model, tasks, task]);

  useEffect(() => bottom.current?.scrollIntoView({ behavior: 'smooth' }), [messages, pendingText]);

  const open = useCallback(async (c: LabConversation) => {
    try {
      const detail = await getConversation(c.id);
      setActive(detail);
      setMessages(detail.messages);
      setModelId(detail.model);
      setLastError(null);
      setSide('none');
    } catch (e) {
      push({ title: 'Conversation introuvable', description: errorMessage(e), variant: 'error' });
    }
  }, [push]);

  const refreshLists = () => { convs.reload(); hist.reload(); };

  const newConversation = () => { setActive(null); setMessages([]); setLastError(null); setSide('none'); };

  const send = async () => {
    const content = text.trim();
    if (!content || !model || sending) return;
    setSending(true);
    setLastError(null);
    setPendingText(content);
    setText('');
    const controller = new AbortController();
    abort.current = controller;
    let conv = active;
    try {
      if (!conv) {
        conv = await createConversation(model.id);
        setActive(conv);
      }
      const reply = await sendLabMessage(conv.id, {
        content, model: model.id, task, temperature,
        language: needsLang ? language : undefined,
        maxTokens: maxTokens ? Number(maxTokens) : undefined,
      }, controller.signal);
      setMessages((prev) => [...prev, { id: `u-${reply.id}`, role: 'user', content, task, model: model.id, provider: null, status: 'ok',
        durationMs: null, promptTokens: null, completionTokens: null, usageEstimated: false, costMicro: null,
        errorCode: null, errorMessage: null, createdAt: new Date().toISOString() }, reply]);
    } catch (e) {
      setLastError(e instanceof RequestAbortedError ? e.message : errorMessage(e));
      if (conv) {
        // Le serveur a conservé la question et l'erreur : on recharge l'état réel de la conversation.
        try { const d = await getConversation(conv.id); setMessages(d.messages); } catch { /* ignoré */ }
      }
    } finally {
      setPendingText(null);
      setSending(false);
      abort.current = null;
      refreshLists();
    }
  };

  const clear = async () => {
    if (!active || !window.confirm('Effacer tous les messages de cette conversation ?')) return;
    try { await clearConversation(active.id); setMessages([]); refreshLists(); } catch (e) {
      push({ title: 'Échec', description: errorMessage(e), variant: 'error' });
    }
  };

  const remove = async (c: LabConversation) => {
    if (!window.confirm(`Supprimer « ${c.title} » ?`)) return;
    try {
      await deleteConversation(c.id);
      if (active?.id === c.id) newConversation();
      refreshLists();
    } catch (e) { push({ title: 'Échec', description: errorMessage(e), variant: 'error' }); }
  };

  const mediaCategory: ModelCategory | null = mode === 'image' || mode === 'video' ? mode : null;
  const mediaModels = (models ?? []).filter((m) => m.category === mediaCategory);
  const usableMedia = mediaModels.filter((m) => m.usable).map(asAIModel);
  const [mediaModel, setMediaModel] = useState('');
  const mediaId = usableMedia.some((m) => m.id === mediaModel) ? mediaModel : usableMedia[0]?.id ?? '';

  const sidebar = (
    <div className="space-y-2">
      <Button size="sm" className="w-full" onClick={newConversation}><MessageSquarePlus className="h-4 w-4" aria-hidden /> Nouvelle conversation</Button>
      {convs.loading && <Skeleton className="h-24" />}
      {convs.error && <ErrorState message={convs.error} onRetry={convs.reload} />}
      {convs.data && convs.data.length === 0 && <p className="p-2 text-xs text-slate-500">Aucune conversation enregistrée.</p>}
      <ul className="space-y-1">
        {convs.data?.map((c) => (
          <li key={c.id} className={`flex items-center gap-1 rounded-lg border px-2 py-1.5 ${active?.id === c.id ? 'border-blue-500/60 bg-blue-500/10' : 'border-ink-600'}`}>
            <button type="button" className="min-w-0 flex-1 text-left" onClick={() => open(c)}>
              <span className="block truncate text-sm text-slate-100">{c.title}</span>
              <span className="block truncate text-xs text-slate-500">{c.model}</span>
            </button>
            <button type="button" aria-label={`Supprimer ${c.title}`} onClick={() => remove(c)} className="rounded p-1 text-slate-500 hover:bg-ink-700 hover:text-red-400">
              <Trash2 className="h-4 w-4" aria-hidden />
            </button>
          </li>
        ))}
      </ul>
    </div>
  );

  const info = (
    <div className="space-y-3 text-sm">
      {!model ? <p className="text-slate-400">Aucun modèle sélectionné.</p> : (
        <>
          <h3 className="font-semibold text-white">{model.name}</h3>
          <p className="text-slate-300">{model.description || 'Description non renseignée.'}</p>
          <p className="text-xs text-slate-400">Fournisseur : {model.provider?.name ?? 'Aucun fournisseur utilisable'}</p>
          <p className="text-xs text-slate-400">Capacités : {model.capabilities.length ? model.capabilities.join(', ') : 'Information non documentée'}</p>
          <p className="text-xs text-slate-400">Tarif : {formatPricingSummary(model.pricing).join(' · ') || 'Tarif non configuré'}</p>
          <p className="text-xs text-slate-400">
            Dernier test réel : {model.lastTestOk === null ? 'jamais testé' : model.lastTestOk ? 'réussi' : 'échoué'}
            {model.lastTestAt && ` (${new Date(model.lastTestAt).toLocaleString('fr-FR')})`}
          </p>
          <p className="text-xs text-amber-300/90">Chaque message est facturé selon ce tarif et débité de votre solde.</p>
        </>
      )}
      <div className="space-y-3 border-t border-ink-600 pt-3">
        <Field label={`Température : ${temperature.toFixed(1)}`} htmlFor="lab-temp">
          <input id="lab-temp" type="range" min={0} max={2} step={0.1} value={temperature} className="w-full"
            onChange={(e) => setTemperature(Number(e.target.value))} />
        </Field>
        <Field label="Longueur max. de la réponse (tokens)" htmlFor="lab-max" hint="Vide = valeur par défaut du serveur (plafonnée côté serveur).">
          <Input id="lab-max" type="number" min={1} max={4096} value={maxTokens} onChange={(e) => setMaxTokens(e.target.value)} />
        </Field>
      </div>
    </div>
  );

  const historyPanel = (
    <div className="space-y-2">
      {hist.loading && <Skeleton className="h-24" />}
      {hist.error && <ErrorState message={hist.error} onRetry={hist.reload} />}
      {hist.data && hist.data.length === 0 && <p className="text-xs text-slate-500">Aucun test pour le moment.</p>}
      <ul className="space-y-1.5">
        {hist.data?.map((h) => (
          <li key={h.id} className="rounded-lg border border-ink-600 p-2 text-xs">
            <div className="flex items-center justify-between gap-2">
              <span className="truncate font-mono text-slate-200">{h.model}</span>
              <Badge tone={h.status === 'ok' ? 'green' : 'red'}>{h.status === 'ok' ? 'Succès' : 'Échec'}</Badge>
            </div>
            <p className="mt-1 text-slate-500">
              {h.provider ?? 'moteur par défaut'} · {h.task}{h.durationMs !== null && ` · ${(h.durationMs / 1000).toFixed(1)} s`}
            </p>
            {h.errorMessage && <p className="mt-1 text-red-300">{h.errorMessage}</p>}
          </li>
        ))}
      </ul>
    </div>
  );

  return (
    <div>
      <PageHeader title="DARK AI CLOUD LAB — AI Model Testing"
        description="Testez les modèles réellement disponibles. Chaque réponse vient du modèle choisi via le routeur d'inférence : rien n'est simulé, rien n'est remplacé silencieusement." />
      <div className="mb-4"><Segmented value={mode} onChange={setMode} options={modes} label="Type de test" /></div>
      {loading && <Skeleton className="h-96" />}
      {error && <ErrorState message={error} onRetry={reload} />}

      {models && mode === 'audio' && (
        <EmptyState title="Audio : aucune capacité disponible"
          description="Le registre ne contient aucun modèle audio (synthèse, transcription, génération) et aucun moteur audio n'est intégré. Cette section n'affiche rien d'inventé." />
      )}

      {models && mediaCategory && (
        <div className="space-y-4">
          {usableMedia.length > 0 ? (
            mediaCategory === 'image'
              ? <ImagePlayground models={usableMedia} modelId={mediaId} onModelChange={setMediaModel} />
              : <VideoPlayground models={usableMedia} modelId={mediaId} onModelChange={setMediaModel} />
          ) : (
            <Notice tone="warning" title={`Aucun modèle ${categoryMeta[mediaCategory].short.toLowerCase()} opérationnel`}>
              Aucun moteur de génération {mediaCategory === 'image' ? "d'image" : 'de vidéo'} n'est intégré : aucune génération n'est possible, et aucun résultat n'est simulé.
              {mediaModels.length > 0 && (
                <ul className="mt-2 list-disc pl-5">
                  {mediaModels.map((m) => <li key={m.id}>{m.name} — {m.unavailableReason}</li>)}
                </ul>
              )}
            </Notice>
          )}
        </div>
      )}

      {models && mode === 'chat' && (
        <>
          {chatModels.filter((m) => m.usable).length === 0 && (
            <Notice tone="warning" title="Aucun modèle de texte ou de code n'est disponible">
              Un modèle devient testable lorsqu'il est installé, déployé et relié à un fournisseur joignable (Admin → Serveurs d'inférence).
            </Notice>
          )}
          <div className="mb-3 flex flex-wrap gap-2 lg:hidden">
            <Button size="sm" variant="secondary" onClick={() => setSide(side === 'convs' ? 'none' : 'convs')}>Conversations</Button>
            <Button size="sm" variant="secondary" onClick={() => setSide(side === 'info' ? 'none' : 'info')}><Info className="h-4 w-4" aria-hidden /> Modèle</Button>
            <Button size="sm" variant="secondary" onClick={() => setSide(side === 'history' ? 'none' : 'history')}><History className="h-4 w-4" aria-hidden /> Historique</Button>
          </div>
          {side !== 'none' && (
            <Card className="mb-3 p-3 lg:hidden">{side === 'convs' ? sidebar : side === 'info' ? info : historyPanel}</Card>
          )}
          <div className="grid gap-4 lg:grid-cols-[240px_minmax(0,1fr)_280px]">
            <Card className="hidden max-h-[75vh] overflow-y-auto p-3 lg:block">{sidebar}</Card>

            <Card className="flex min-h-[60vh] min-w-0 flex-col p-0">
              <div className="flex flex-wrap items-center gap-2 border-b border-ink-600 p-3">
                <Button size="sm" variant="secondary" onClick={() => setPickerOpen(true)}>
                  {model ? model.name : 'Choisir un modèle'}
                </Button>
                {model && <Badge tone={model.usable ? 'green' : 'amber'}>{model.usable ? 'Disponible' : 'Indisponible'}</Badge>}
                {tasks.length > 1 && (
                  <Select aria-label="Tâche" className="h-8 w-48 text-xs" value={task} onChange={(e) => setTask(e.target.value)}>
                    {tasks.map((t) => <option key={t.key} value={t.key}>{t.label}</option>)}
                  </Select>
                )}
                {needsLang && (
                  <Select aria-label="Langue cible" className="h-8 w-32 text-xs" value={language} onChange={(e) => setLanguage(e.target.value)}>
                    {LANGS.map((l) => <option key={l} value={l}>{l}</option>)}
                  </Select>
                )}
                <div className="ml-auto flex gap-2">
                  <Button size="sm" variant="ghost" onClick={newConversation}><MessageSquarePlus className="h-4 w-4" aria-hidden /> Nouvelle</Button>
                  <Button size="sm" variant="ghost" disabled={!active || messages.length === 0} onClick={clear}><Eraser className="h-4 w-4" aria-hidden /> Effacer</Button>
                </div>
              </div>
              {model && !model.usable && (
                <div className="p-3"><Notice tone="error" title="Ce modèle est indisponible">{model.unavailableReason}</Notice></div>
              )}
              <div className="flex-1 space-y-4 overflow-y-auto p-4" aria-live="polite">
                {messages.length === 0 && !pendingText && (
                  <p className="py-10 text-center text-sm text-slate-500">Envoyez un message pour interroger le modèle sélectionné.</p>
                )}
                {messages.map((m) => (
                  <div key={m.id} className={m.role === 'user' ? 'ml-auto max-w-[85%] rounded-xl bg-blue-600/20 p-3' : 'max-w-[95%] rounded-xl bg-ink-800 p-3'}>
                    {m.status === 'error'
                      ? <p className="text-sm text-red-300">Erreur : {m.errorMessage ?? m.errorCode ?? 'inconnue'}{m.errorCode && ` (${m.errorCode})`}</p>
                      : <MessageContent content={m.content} />}
                    {m.role === 'assistant' && <Meta m={m} />}
                  </div>
                ))}
                {pendingText && (
                  <>
                    <div className="ml-auto max-w-[85%] rounded-xl bg-blue-600/20 p-3"><MessageContent content={pendingText} /></div>
                    <p role="status" className="animate-pulse text-sm text-slate-400">Génération en cours… (aucune estimation de progression : le fournisseur n'en communique pas)</p>
                  </>
                )}
                {lastError && <Notice tone="error" title="La génération a échoué">{lastError}</Notice>}
                <div ref={bottom} />
              </div>
              <form className="border-t border-ink-600 p-3" onSubmit={(e) => { e.preventDefault(); void send(); }}>
                <Textarea aria-label="Message" rows={3} maxLength={8000} placeholder="Votre message…" value={text}
                  onChange={(e) => setText(e.target.value)}
                  onKeyDown={(e) => { if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) { e.preventDefault(); void send(); } }} />
                <div className="mt-2 flex items-center justify-between gap-2">
                  <span className="text-xs text-slate-500">{text.length} / 8000 · Ctrl+Entrée pour envoyer</span>
                  {sending ? (
                    <Button type="button" variant="danger" onClick={() => abort.current?.abort()}><Square className="h-4 w-4" aria-hidden /> Arrêter l&apos;attente</Button>
                  ) : (
                    <Button type="submit" disabled={!text.trim() || !model?.usable}><Send className="h-4 w-4" aria-hidden /> Envoyer</Button>
                  )}
                </div>
                {sending && <p className="mt-1 text-xs text-slate-500">« Arrêter » interrompt l&apos;attente côté navigateur ; les fournisseurs n&apos;offrent pas d&apos;annulation côté serveur et la génération peut être facturée.</p>}
              </form>
            </Card>

            <Card className="hidden max-h-[75vh] space-y-4 overflow-y-auto p-3 lg:block">
              {info}
              <div className="border-t border-ink-600 pt-3"><h3 className="mb-2 text-sm font-semibold text-white">Historique des tests</h3>{historyPanel}</div>
            </Card>
          </div>
          <ModelPicker open={pickerOpen} onClose={() => setPickerOpen(false)} models={models} selected={modelId}
            categories={['text', 'code']} onSelect={setModelId} />
        </>
      )}
    </div>
  );
}
