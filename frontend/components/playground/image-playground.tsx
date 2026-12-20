'use client';

import { useState } from 'react';
import { ImageOff, Sparkles } from 'lucide-react';
import { BackendNotConnectedError, errorMessage } from '@/services/api';
import { generateImages } from '@/services/generations';
import type { AIModel, ImageRequest } from '@/types';
import { Button } from '@/components/ui/button';
import { Card, CardBody, CardHeader } from '@/components/ui/card';
import { Field, Select, Textarea } from '@/components/ui/form';
import { Notice } from '@/components/ui/states';
import { ModelPicker, RequestPreview, UnavailableNotice } from './shared';

type Status = 'idle' | 'loading' | 'done' | 'unavailable' | 'error';

const sizes = ['512x512', '768x768', '1024x1024', '1024x1792', '1792x1024'];

export function ImagePlayground({
  models,
  modelId,
  onModelChange,
}: {
  models: AIModel[];
  modelId: string;
  onModelChange: (id: string) => void;
}) {
  const [prompt, setPrompt] = useState('');
  const [size, setSize] = useState('1024x1024');
  const [count, setCount] = useState(1);
  const [status, setStatus] = useState<Status>('idle');
  const [urls, setUrls] = useState<string[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [formError, setFormError] = useState<string | null>(null);

  const payload: ImageRequest = { model: modelId, prompt, size, n: count };

  const generate = async () => {
    if (!prompt.trim()) {
      setFormError("Décrivez l'image à générer.");
      return;
    }
    setFormError(null);
    setError(null);
    setUrls([]);
    setStatus('loading');
    try {
      const result = await generateImages(payload);
      setUrls(result.urls);
      setStatus('done');
    } catch (e) {
      if (e instanceof BackendNotConnectedError) setStatus('unavailable');
      else {
        setError(errorMessage(e));
        setStatus('error');
      }
    }
  };

  return (
    <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_320px]">
      <div className="space-y-6">
        <Card>
          <CardHeader title="Prompt" />
          <CardBody className="space-y-4">
            <Field label="Description de l'image" htmlFor="pg-image-prompt" error={formError}>
              <Textarea
                id="pg-image-prompt"
                rows={5}
                value={prompt}
                onChange={(e) => {
                  setPrompt(e.target.value);
                  setFormError(null);
                }}
                invalid={Boolean(formError)}
                placeholder="Ex. Un centre de données futuriste la nuit, lumières bleues."
              />
            </Field>
            <Button onClick={generate} loading={status === 'loading'}>
              <Sparkles className="h-4 w-4" aria-hidden /> Générer
            </Button>
          </CardBody>
        </Card>

        <Card>
          <CardHeader title="Aperçu" />
          <CardBody className="space-y-4">
            {status === 'unavailable' && <UnavailableNotice />}
            {status === 'error' && <Notice tone="error">{error}</Notice>}
            <div className="grid gap-3 sm:grid-cols-2" aria-live="polite">
              {status === 'done' && urls.length > 0
                ? urls.map((url) => (
                    // eslint-disable-next-line @next/next/no-img-element
                    <img key={url} src={url} alt={`Image générée : ${prompt}`} className="w-full rounded-lg border border-ink-600" />
                  ))
                : Array.from({ length: count }, (_, i) => (
                    <div
                      key={i}
                      className="flex aspect-square flex-col items-center justify-center gap-2 rounded-lg border border-dashed border-ink-500 bg-ink-900 text-center text-xs text-slate-500"
                    >
                      <ImageOff className="h-6 w-6" aria-hidden />
                      {status === 'loading' ? 'Génération en cours…' : 'Aucune image générée'}
                    </div>
                  ))}
            </div>
          </CardBody>
        </Card>

        <RequestPreview payload={payload} />
      </div>

      <Card className="h-fit">
        <CardHeader title="Paramètres" />
        <CardBody className="space-y-5">
          <ModelPicker id="pg-image-model" models={models} value={modelId} onChange={onModelChange} />
          <Field label="Résolution" htmlFor="pg-image-size">
            <Select id="pg-image-size" value={size} onChange={(e) => setSize(e.target.value)}>
              {sizes.map((s) => (
                <option key={s} value={s}>
                  {s}
                </option>
              ))}
            </Select>
          </Field>
          <Field label="Nombre d'images" htmlFor="pg-image-count">
            <Select id="pg-image-count" value={count} onChange={(e) => setCount(Number(e.target.value))}>
              {[1, 2, 3, 4].map((n) => (
                <option key={n} value={n}>
                  {n}
                </option>
              ))}
            </Select>
          </Field>
        </CardBody>
      </Card>
    </div>
  );
}
