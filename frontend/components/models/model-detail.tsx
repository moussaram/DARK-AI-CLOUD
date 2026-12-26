'use client';

import Link from 'next/link';
import { ArrowLeft, CheckCircle2, FlaskConical } from 'lucide-react';
import { formatPricingSummary } from '@/config/pricing';
import { useService } from '@/hooks/use-service';
import { snippetsForModel } from '@/lib/code-examples';
import { getModel, getModelLive, getModelPricing } from '@/services/models';
import { buttonClasses } from '@/components/ui/button';
import { Badge } from '@/components/ui/badge';
import { Card, CardBody, CardHeader } from '@/components/ui/card';
import { CodeBlock } from '@/components/ui/code-block';
import { EmptyState, ErrorState, Notice, Skeleton, SourceBadge } from '@/components/ui/states';
import { CategoryBadge, CategoryIcon, StatusBadge } from './category';

export function ModelDetail({
  id,
  backHref,
  testBase = '/dashboard/lab',
  live = false,
}: {
  id: string;
  backHref: string;
  testBase?: string;
  live?: boolean;
}) {
  const { data: model, source, loading, error, reload } = useService(() => (live ? getModelLive(id) : getModel(id)), `${live ? 'live:' : ''}${id}`);

  const back = (
    <Link href={backHref} className="mb-6 inline-flex items-center gap-2 text-sm text-slate-400 hover:text-white">
      <ArrowLeft className="h-4 w-4" aria-hidden /> Retour au catalogue
    </Link>
  );

  if (loading)
    return (
      <div aria-busy="true">
        {back}
        <Skeleton className="mb-4 h-24" />
        <Skeleton className="h-64" />
      </div>
    );
  if (error)
    return (
      <div>
        {back}
        <ErrorState message={error} onRetry={reload} />
      </div>
    );
  if (!model)
    return (
      <div>
        {back}
        <EmptyState title="Modèle introuvable" description={`Aucun modèle ne porte l'identifiant « ${id} ».`} />
      </div>
    );

  const priceLines = formatPricingSummary(getModelPricing(model));

  return (
    <div>
      {back}

      <div className="mb-6 flex flex-wrap items-start justify-between gap-4">
        <div className="flex items-start gap-4">
          <CategoryIcon category={model.category} className="h-14 w-14" />
          <div>
            <h1 className="text-2xl font-semibold text-white">{model.name}</h1>
            <p className="mt-1 font-mono text-sm text-slate-500">{model.id}</p>
            <div className="mt-3 flex flex-wrap items-center gap-2">
              <CategoryBadge category={model.category} />
              <StatusBadge status={model.status} />
              <SourceBadge source={source} />
            </div>
          </div>
        </div>
        <Link href={`${testBase}?model=${model.id}`} className={buttonClasses('primary', 'md')}>
          <FlaskConical className="h-4 w-4" aria-hidden /> Tester
        </Link>
      </div>

      {model.status !== 'available' && (
        <div className="mb-6">
          <Notice tone="warning" title="Ce modèle n'est pas encore déployé">
            Le backend n'est pas connecté : les informations ci-dessous décrivent le modèle prévu et le
            format d'API envisagé. Aucune génération réelle n'est possible pour le moment.
          </Notice>
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="space-y-6 lg:col-span-2">
          <Card>
            <CardHeader title="Présentation" />
            <CardBody>
              <p className="text-sm leading-relaxed text-slate-300">{model.description}</p>
              <ul className="mt-4 flex flex-wrap gap-1.5" aria-label="Capacités">
                {model.capabilities.map((c) => (
                  <li key={c}>
                    <Badge>{c}</Badge>
                  </li>
                ))}
              </ul>
            </CardBody>
          </Card>

          <Card>
            <CardHeader title="Fonctionnalités" />
            <CardBody>
              <ul className="space-y-2.5">
                {model.features.map((feature) => (
                  <li key={feature} className="flex items-start gap-2.5 text-sm text-slate-300">
                    <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-blue-400" aria-hidden />
                    {feature}
                  </li>
                ))}
              </ul>
            </CardBody>
          </Card>

          <Card>
            <CardHeader title="Exemple de code API" description="Contrat prévisionnel, à valider avec le backend." />
            <CardBody>
              <CodeBlock snippets={snippetsForModel(model)} />
            </CardBody>
          </Card>
        </div>

        <div className="space-y-6">
          <Card>
            <CardHeader title="Exemples d'utilisation" />
            <CardBody>
              <ul className="list-disc space-y-1.5 pl-5 text-sm text-slate-300">
                {model.useCases.map((useCase) => (
                  <li key={useCase}>{useCase}</li>
                ))}
              </ul>
            </CardBody>
          </Card>

          <Card>
            <CardHeader title="Informations techniques" />
            <CardBody>
              <dl className="space-y-3 text-sm">
                {model.tech.map((item) => (
                  <div key={item.label}>
                    <dt className="text-xs uppercase tracking-wide text-slate-500">{item.label}</dt>
                    <dd className="mt-0.5 break-words font-mono text-slate-200">{item.value}</dd>
                  </div>
                ))}
              </dl>
            </CardBody>
          </Card>

          <Card>
            <CardHeader title="Tarification" />
            <CardBody>
              {priceLines.length > 0 ? (
                <ul className="space-y-1.5 text-sm text-slate-300">
                  {priceLines.map((line) => (
                    <li key={line}>{line}</li>
                  ))}
                </ul>
              ) : (
                <p className="text-sm text-slate-400">
                  Aucun tarif n'est configuré pour ce modèle. Les prix seront affichés ici dès leur publication.
                </p>
              )}
            </CardBody>
          </Card>
        </div>
      </div>
    </div>
  );
}
