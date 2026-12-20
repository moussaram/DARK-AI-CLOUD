'use client';

import { useEffect, useState } from 'react';
import { Film, ImagePlus, Sparkles, X } from 'lucide-react';
import { BackendNotConnectedError, errorMessage } from '@/services/api';
import { createVideo, getVideoJob } from '@/services/generations';
import type { AIModel, VideoJob, VideoRequest } from '@/types';
import { Button } from '@/components/ui/button';
import { Card, CardBody, CardHeader } from '@/components/ui/card';
import { Field, Select, Textarea } from '@/components/ui/form';
import { Notice } from '@/components/ui/states';
import { ModelPicker, RequestPreview, Stepper, UnavailableNotice, type StepState } from './shared';

type Phase = 'idle' | 'submitting' | 'tracking' | 'unavailable' | 'error';

const MAX_IMAGE_BYTES = 10 * 1024 * 1024;

export function VideoPlayground({
  models,
  modelId,
  onModelChange,
}: {
  models: AIModel[];
  modelId: string;
  onModelChange: (id: string) => void;
}) {
  const [prompt, setPrompt] = useState('');
  const [duration, setDuration] = useState(5);
  const [resolution, setResolution] = useState('720p');
  const [file, setFile] = useState<File | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [phase, setPhase] = useState<Phase>('idle');
  const [job, setJob] = useState<VideoJob | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [formError, setFormError] = useState<string | null>(null);

  const payload: VideoRequest = { model: modelId, prompt, duration_seconds: duration, resolution };

  // Aperçu local de l'image de référence : l'URL est libérée à chaque changement.
  useEffect(() => {
    if (!file) {
      setPreviewUrl(null);
      return;
    }
    const url = URL.createObjectURL(file);
    setPreviewUrl(url);
    return () => URL.revokeObjectURL(url);
  }, [file]);

  // Suivi de la tâche : interrogation périodique tant qu'elle n'est pas terminée.
  const jobId = job?.job_id;
  const jobStatus = job?.status;
  useEffect(() => {
    if (!jobId || (jobStatus !== 'queued' && jobStatus !== 'running')) return;
    const timer = setTimeout(async () => {
      try {
        setJob(await getVideoJob(jobId));
      } catch (e) {
        setError(errorMessage(e));
        setPhase('error');
      }
    }, 4000);
    return () => clearTimeout(timer);
  }, [jobId, jobStatus]);

  const onFile = (selected: File | undefined) => {
    if (!selected) return;
    if (!selected.type.startsWith('image/')) {
      setFormError('Le fichier doit être une image.');
      return;
    }
    if (selected.size > MAX_IMAGE_BYTES) {
      setFormError("L'image ne doit pas dépasser 10 Mo.");
      return;
    }
    setFormError(null);
    setFile(selected);
  };

  const generate = async () => {
    if (!prompt.trim()) {
      setFormError('Décrivez la vidéo à générer.');
      return;
    }
    setFormError(null);
    setError(null);
    setJob(null);
    setPhase('submitting');
    try {
      const created = await createVideo(payload, file);
      setJob(created);
      setPhase('tracking');
    } catch (e) {
      if (e instanceof BackendNotConnectedError) setPhase('unavailable');
      else {
        setError(errorMessage(e));
        setPhase('error');
      }
    }
  };

  const status = job?.status;
  const steps: { label: string; state: StepState }[] = [
    { label: 'Requête envoyée', state: phase === 'submitting' ? 'active' : job ? 'done' : 'pending' },
    { label: 'En file d\'attente', state: status === 'queued' ? 'active' : status === 'running' || status === 'completed' ? 'done' : 'pending' },
    { label: 'Génération', state: status === 'running' ? 'active' : status === 'completed' ? 'done' : 'pending' },
    {
      label: status === 'failed' ? 'Échec de la génération' : 'Terminé',
      state: status === 'completed' ? 'done' : status === 'failed' ? 'error' : 'pending',
    },
  ];

  return (
    <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_320px]">
      <div className="space-y-6">
        <Card>
          <CardHeader title="Prompt" />
          <CardBody className="space-y-4">
            <Field label="Description de la vidéo" htmlFor="pg-video-prompt" error={formError}>
              <Textarea
                id="pg-video-prompt"
                rows={5}
                value={prompt}
                onChange={(e) => {
                  setPrompt(e.target.value);
                  setFormError(null);
                }}
                invalid={Boolean(formError)}
                placeholder="Ex. Un drone survole une ville illuminée au crépuscule."
              />
            </Field>

            <div>
              <p className="mb-1.5 text-sm font-medium text-slate-200">Image de référence (optionnelle)</p>
              {file && previewUrl ? (
                <div className="flex items-center gap-3 rounded-lg border border-ink-600 bg-ink-900 p-2.5">
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img src={previewUrl} alt="Image de référence sélectionnée" className="h-14 w-14 rounded object-cover" />
                  <span className="min-w-0 flex-1 truncate text-sm text-slate-300">{file.name}</span>
                  <Button variant="ghost" size="sm" onClick={() => setFile(null)} aria-label="Retirer l'image">
                    <X className="h-4 w-4" />
                  </Button>
                </div>
              ) : (
                <label className="flex cursor-pointer items-center gap-3 rounded-lg border border-dashed border-ink-500 bg-ink-900 px-4 py-4 text-sm text-slate-400 hover:border-blue-500/60 hover:text-white">
                  <ImagePlus className="h-5 w-5" aria-hidden />
                  Choisir une image (PNG, JPG, WebP — 10 Mo max)
                  <input
                    type="file"
                    accept="image/*"
                    className="sr-only"
                    onChange={(e) => onFile(e.target.files?.[0])}
                  />
                </label>
              )}
            </div>

            <Button onClick={generate} loading={phase === 'submitting'}>
              <Sparkles className="h-4 w-4" aria-hidden /> Générer
            </Button>
          </CardBody>
        </Card>

        <div className="grid gap-6 lg:grid-cols-2">
          <Card>
            <CardHeader title="Suivi du statut" />
            <CardBody className="space-y-4">
              {phase === 'unavailable' && <UnavailableNotice />}
              {phase === 'error' && <Notice tone="error">{error}</Notice>}
              {status === 'failed' && job?.error && <Notice tone="error">{job.error}</Notice>}
              {phase === 'idle' ? (
                <p className="text-sm text-slate-500">Le suivi de votre génération apparaîtra ici.</p>
              ) : (
                <Stepper steps={steps} />
              )}
              {job && <p className="font-mono text-xs text-slate-500">job_id : {job.job_id}</p>}
            </CardBody>
          </Card>

          <Card>
            <CardHeader title="Aperçu du résultat" />
            <CardBody>
              {status === 'completed' && job?.url ? (
                <video src={job.url} controls className="w-full rounded-lg border border-ink-600" />
              ) : (
                <div className="flex aspect-video flex-col items-center justify-center gap-2 rounded-lg border border-dashed border-ink-500 bg-ink-900 text-xs text-slate-500">
                  <Film className="h-6 w-6" aria-hidden />
                  Aucune vidéo générée
                </div>
              )}
            </CardBody>
          </Card>
        </div>

        <RequestPreview payload={{ ...payload, reference_image: file ? file.name : null }} />
      </div>

      <Card className="h-fit">
        <CardHeader title="Paramètres" />
        <CardBody className="space-y-5">
          <ModelPicker id="pg-video-model" models={models} value={modelId} onChange={onModelChange} />
          <Field label="Durée" htmlFor="pg-video-duration">
            <Select id="pg-video-duration" value={duration} onChange={(e) => setDuration(Number(e.target.value))}>
              {[3, 5, 8, 10].map((d) => (
                <option key={d} value={d}>
                  {d} secondes
                </option>
              ))}
            </Select>
          </Field>
          <Field label="Résolution" htmlFor="pg-video-res">
            <Select id="pg-video-res" value={resolution} onChange={(e) => setResolution(e.target.value)}>
              {['480p', '720p', '1080p'].map((r) => (
                <option key={r} value={r}>
                  {r}
                </option>
              ))}
            </Select>
          </Field>
        </CardBody>
      </Card>
    </div>
  );
}
