'use client';

import { useState } from 'react';
import { Copy, Eraser, Send } from 'lucide-react';
import { useCopy } from '@/hooks/use-copy';
import { BackendNotConnectedError, errorMessage } from '@/services/api';
import { sendChat } from '@/services/generations';
import type { AIModel, ChatRequest } from '@/types';
import { Button } from '@/components/ui/button';
import { Card, CardBody, CardHeader } from '@/components/ui/card';
import { Field, Textarea } from '@/components/ui/form';
import { Notice } from '@/components/ui/states';
import { ModelPicker, RequestPreview, UnavailableNotice } from './shared';

type Status = 'idle' | 'loading' | 'done' | 'unavailable' | 'error';

export function TextPlayground({
  models,
  modelId,
  onModelChange,
  category,
}: {
  models: AIModel[];
  modelId: string;
  onModelChange: (id: string) => void;
  category: 'text' | 'code';
}) {
  const [prompt, setPrompt] = useState('');
  const [system, setSystem] = useState('');
  const [temperature, setTemperature] = useState(0.7);
  const [maxTokens, setMaxTokens] = useState(512);
  const [response, setResponse] = useState('');
  const [status, setStatus] = useState<Status>('idle');
  const [error, setError] = useState<string | null>(null);
  const [formError, setFormError] = useState<string | null>(null);
  const { copied, copy } = useCopy();

  const payload: ChatRequest = {
    model: modelId,
    messages: [
      ...(system.trim() ? [{ role: 'system' as const, content: system.trim() }] : []),
      { role: 'user' as const, content: prompt },
    ],
    temperature,
    max_tokens: maxTokens,
  };

  const send = async () => {
    if (!prompt.trim()) {
      setFormError('Saisissez un prompt avant d\'envoyer.');
      return;
    }
    if (!modelId) {
      setFormError('Sélectionnez un modèle.');
      return;
    }
    setFormError(null);
    setError(null);
    setResponse('');
    setStatus('loading');
    try {
      const result = await sendChat(payload);
      setResponse(result.content);
      setStatus('done');
    } catch (e) {
      if (e instanceof BackendNotConnectedError) setStatus('unavailable');
      else {
        setError(errorMessage(e));
        setStatus('error');
      }
    }
  };

  const clear = () => {
    setPrompt('');
    setSystem('');
    setResponse('');
    setStatus('idle');
    setError(null);
    setFormError(null);
  };

  return (
    <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_320px]">
      <div className="space-y-6">
        <Card>
          <CardHeader title="Prompt" />
          <CardBody className="space-y-4">
            <Field label="Instruction système (optionnelle)" htmlFor="pg-system">
              <Textarea
                id="pg-system"
                rows={2}
                className="min-h-[64px]"
                value={system}
                onChange={(e) => setSystem(e.target.value)}
                placeholder="Ex. Tu es un assistant concis."
              />
            </Field>
            <Field label="Votre prompt" htmlFor="pg-prompt" error={formError}>
              <Textarea
                id="pg-prompt"
                rows={6}
                value={prompt}
                onChange={(e) => {
                  setPrompt(e.target.value);
                  setFormError(null);
                }}
                invalid={Boolean(formError)}
                placeholder={
                  category === 'code'
                    ? 'Ex. Écris une fonction Python qui valide une adresse e-mail.'
                    : 'Ex. Explique l\'intelligence artificielle en trois phrases.'
                }
              />
            </Field>
            <div className="flex flex-wrap gap-2">
              <Button onClick={send} loading={status === 'loading'}>
                <Send className="h-4 w-4" aria-hidden /> Envoyer
              </Button>
              <Button variant="secondary" onClick={clear}>
                <Eraser className="h-4 w-4" aria-hidden /> Effacer
              </Button>
            </div>
          </CardBody>
        </Card>

        <Card>
          <CardHeader
            title="Réponse"
            action={
              <Button variant="secondary" size="sm" disabled={!response} onClick={() => copy(response)}>
                <Copy className="h-3.5 w-3.5" aria-hidden /> {copied ? 'Copié' : 'Copier'}
              </Button>
            }
          />
          <CardBody>
            {status === 'idle' && <p className="text-sm text-slate-500">La réponse du modèle apparaîtra ici.</p>}
            {status === 'loading' && <p className="text-sm text-slate-400" aria-live="polite">Génération en cours…</p>}
            {status === 'unavailable' && <UnavailableNotice />}
            {status === 'error' && <Notice tone="error">{error}</Notice>}
            {status === 'done' && (
              <pre className="whitespace-pre-wrap break-words font-sans text-sm leading-relaxed text-slate-200">
                {response}
              </pre>
            )}
          </CardBody>
        </Card>

        <RequestPreview payload={payload} />
      </div>

      <Card className="h-fit">
        <CardHeader title="Paramètres" />
        <CardBody className="space-y-5">
          <ModelPicker id="pg-text-model" models={models} value={modelId} onChange={onModelChange} />
          <Field label={`Température : ${temperature.toFixed(1)}`} htmlFor="pg-temp" hint="Plus la valeur est haute, plus la réponse est créative.">
            <input
              id="pg-temp"
              type="range"
              min={0}
              max={2}
              step={0.1}
              value={temperature}
              onChange={(e) => setTemperature(Number(e.target.value))}
              className="w-full accent-blue-500"
            />
          </Field>
          <Field label={`Longueur maximale : ${maxTokens} tokens`} htmlFor="pg-max">
            <input
              id="pg-max"
              type="range"
              min={64}
              max={4096}
              step={64}
              value={maxTokens}
              onChange={(e) => setMaxTokens(Number(e.target.value))}
              className="w-full accent-blue-500"
            />
          </Field>
        </CardBody>
      </Card>
    </div>
  );
}
