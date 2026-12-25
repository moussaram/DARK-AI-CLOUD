'use client';

import Link from 'next/link';
import type { ReactNode } from 'react';
import { ArrowLeft, ExternalLink } from 'lucide-react';
import { formatPricingSummary } from '@/config/pricing';
import { useService } from '@/hooks/use-service';
import { getCatalogEntry } from '@/services/catalog';
import type { CatalogEntry } from '@/types';
import { Badge } from '@/components/ui/badge';
import { buttonClasses } from '@/components/ui/button';
import { Card } from '@/components/ui/card';
import { ErrorState, Skeleton } from '@/components/ui/states';
import { CategoryBadge, CategoryIcon } from '@/components/models/category';
import { ND, commercialLabel, listOrND, orND, versionFromName } from './format';

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <Card className="p-5">
      <h2 className="mb-3 text-sm font-semibold uppercase tracking-wide text-slate-400">{title}</h2>
      <dl className="divide-y divide-ink-600/60">{children}</dl>
    </Card>
  );
}

function Row({ label, value, note }: { label: string; value: ReactNode; note?: string | null }) {
  const missing = value === ND;
  return (
    <div className="grid gap-1 py-2.5 sm:grid-cols-[14rem_1fr] sm:gap-4">
      <dt className="text-sm text-slate-500">{label}</dt>
      <dd className={missing ? 'text-sm italic text-slate-500' : 'text-sm text-slate-200'}>
        {value}
        {note && <span className="mt-0.5 block text-xs text-slate-500">{note}</span>}
      </dd>
    </div>
  );
}

function Quotes({ items }: { items: string[] | null | undefined }) {
  if (!items || items.length === 0) return <>{ND}</>;
  return (
    <ul className="space-y-1.5">
      {items.map((q) => (
        <li key={q} className="border-l-2 border-ink-500 pl-3 text-slate-300">
          « {q} »
        </li>
      ))}
    </ul>
  );
}

const gb = (v: number | null | undefined) => (v === null || v === undefined ? ND : `${v} Go`);

export function CatalogDetail({ slug, backHref = '/catalog' }: { slug: string; backHref?: string }) {
  const { data: result, loading, error, reload } = useService(() => getCatalogEntry(slug), slug);
  const entry = result;

  return (
    <div>
      <Link href={backHref} className="mb-4 inline-flex items-center gap-1.5 text-sm text-slate-400 hover:text-white">
        <ArrowLeft className="h-4 w-4" aria-hidden /> Retour au catalogue
      </Link>
      {loading && <Skeleton className="h-96" />}
      {error && <ErrorState message={error} onRetry={reload} />}
      {entry && <Sheet entry={entry} />}
    </div>
  );
}

function Sheet({ entry }: { entry: CatalogEntry }) {
  const d = entry.datasheet;
  const req = d.requirements;
  const lic = d.license;
  const price = formatPricingSummary(entry.pricing);
  const isMedia = entry.category === 'image' || entry.category === 'video';
  const version = versionFromName(d.officialName);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-start gap-4">
        <CategoryIcon category={entry.category} />
        <div className="min-w-0 flex-1">
          <h1 className="text-2xl font-semibold tracking-tight text-white">{d.officialName ?? entry.name}</h1>
          <p className="mt-1 font-mono text-xs text-slate-500">{entry.repo}</p>
          <div className="mt-3 flex flex-wrap gap-2">
            <CategoryBadge category={entry.category} />
            <Badge>{entry.family}</Badge>
            <Badge tone={entry.deploymentStatus === 'Déployé et disponible' ? 'green' : 'neutral'}>{entry.deploymentStatus}</Badge>
            <Badge>{entry.installationStatus}</Badge>
            {d.gated && <Badge tone="amber">Accès soumis à acceptation</Badge>}
          </div>
        </div>
        {entry.registryModelId ? (
          <Link href={`/dashboard/lab?model=${encodeURIComponent(entry.registryModelId)}`} className={buttonClasses('primary', 'sm')}>
            Tester ce modèle
          </Link>
        ) : (
          <span className="text-xs text-slate-500">Non enregistré dans le registre : pas encore testable.</span>
        )}
        {d.repoUrl && (
          <a href={d.repoUrl} target="_blank" rel="noreferrer noopener" className={buttonClasses('secondary', 'sm')}>
            Source officielle <ExternalLink className="ml-1.5 h-3.5 w-3.5" aria-hidden />
          </a>
        )}
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <Section title="Identité">
          <Row label="Nom officiel complet" value={orND(d.officialName)} />
          <Row label="Numéro de version" value={orND(version)} note={version ? "Lu dans le nom officiel du dépôt" : null} />
          <Row label="Famille" value={entry.family} />
          <Row label="Organisation / créateur" value={orND(d.organization)} />
          <Row label="Dépôt officiel (identifiant exact)" value={<span className="font-mono">{entry.repo}</span>} />
          <Row label="Date de publication" value={orND(d.releasedAt)} note={d.releasedNote} />
          <Row label="Dernière modification" value={orND(d.lastModified)} />
        </Section>

        <Section title="Description et capacités">
          <Row label="Description détaillée" value={d.description ? <span className="whitespace-pre-line">{d.description}</span> : ND}
            note={d.descriptionNote} />
          <Row label="Fonctionnalités et capacités" value={listOrND(d.declaredTasks)}
            note={d.declaredTasks ? 'Tâches déclarées dans les métadonnées Hugging Face' : null} />
          <Row label="Cas d'usage" value={<Quotes items={d.card?.useCaseExcerpts} />}
            note={d.card?.useCaseExcerpts ? 'Citations de la model card officielle' : 'La model card ne les indique pas explicitement.'} />
          {isMedia && <Row label="Classes de pipeline" value={listOrND(d.pipelineClasses)} />}
          {isMedia && <Row label="Résolutions mentionnées" value={listOrND(d.card?.mentionedResolutions)} />}
          {isMedia && <Row label="Fréquence d'images mentionnée" value={listOrND(d.card?.mentionedFps)} />}
          {isMedia && <Row label="Nombre d'images (frames) mentionné" value={listOrND(d.card?.mentionedFrames)} />}
          {isMedia && entry.category === 'video' && <Row label="Durées mentionnées" value={listOrND(d.card?.mentionedDurations)} />}
          {isMedia && <Row label="Capacités et paramètres (citations)" value={<Quotes items={d.card?.mediaExcerpts} />}
            note={d.card?.mediaExcerpts ? 'Citations de la model card officielle, sans interprétation' : null} />}
        </Section>

        <Section title="Architecture et taille">
          <Row label="Architecture du modèle" value={orND(d.architecture)} />
          <Row label="Type de modèle" value={orND(d.modelType)} />
          <Row label="Détails d'architecture"
            value={d.architectureDetails ? Object.entries(d.architectureDetails).map(([k, v]) => `${k} : ${v}`).join(' · ') : ND} />
          <Row label="Nombre de paramètres" value={d.parametersBillion != null ? `${d.parametersBillion} milliards` : ND} />
          <Row label="Fenêtre de contexte" value={d.contextLength != null ? `${d.contextLength.toLocaleString('fr-FR')} jetons` : ND} />
          <Row label="Précisions des poids" value={listOrND(d.precisions)} />
        </Section>

        <Section title="Fichiers, formats, quantifications">
          <Row label="Taille des poids à télécharger" value={gb(d.weightsSizeGb)}
            note={d.weightsSizeGb != null ? `Somme des ${d.weightsFileCount} fichier(s) de poids du dépôt` : null} />
          <Row label="Stockage total du dépôt" value={gb(d.repoStorageGb)} />
          <Row label="Formats de fichiers" value={listOrND(d.weightsFormats)} />
          <Row label="Modèle de base" value={orND(d.baseModel)} />
          <Row label="Dépôts quantifiés officiels"
            value={d.officialQuantizedRepos ? (
              <ul className="space-y-1">
                {d.officialQuantizedRepos.map((r) => (
                  <li key={r}><a className="font-mono text-blue-300 underline" href={`https://huggingface.co/${r}`} target="_blank" rel="noreferrer noopener">{r}</a></li>
                ))}
              </ul>
            ) : ND}
            note="Dépôts de la même organisation déclarés comme quantifiés de ce modèle" />
          <Row label="Quantifications mentionnées" value={listOrND(d.card?.mentionedQuantizations)}
            note={d.card?.mentionedQuantizations ? 'Termes présents dans la model card' : null} />
        </Section>

        <Section title="Ressources nécessaires">
          <Row label="RAM minimale" value={gb(req?.ramMinGb)} />
          <Row label="RAM recommandée" value={gb(req?.ramRecommendedGb)} />
          <Row label="CPU nécessaire" value={orND(req?.cpu)} />
          <Row label="GPU compatible" value={orND(req?.gpu)} />
          <Row label="VRAM minimale" value={gb(req?.vramMinGb)} />
          <Row label="VRAM recommandée" value={gb(req?.vramRecommendedGb)} />
          <Row label="Mentions matérielles de la model card" value={<Quotes items={d.card?.hardwareExcerpts} />}
            note={d.card?.hardwareExcerpts ? "Citations : conditions de test et unités propres à l'éditeur" : "L'éditeur ne publie pas d'exigences matérielles dans la model card."} />
          <Row label="Espace disque nécessaire" value={gb(req?.diskGb)} note={req?.diskGb != null ? 'Taille des poids ; hors cache et fichiers temporaires' : null} />
          {req?.lowerBoundMemoryGb != null && (
            <Row label="Borne inférieure de mémoire" value={`≥ ${req.lowerBoundMemoryGb} Go`}
              note="Calcul : taille des poids. Ce n'est pas une exigence publiée par l'éditeur." />
          )}
        </Section>

        <Section title="Moteurs, licence et commercial">
          <Row label="Moteurs d'inférence compatibles" value={listOrND(d.engines)} note={d.enginesNote} />
          <Row label="Moteurs cités par l'éditeur" value={listOrND(d.card?.mentionedEngines)}
            note={d.card?.mentionedEngines ? 'Présents dans le texte de la model card' : null} />
          <Row label="Licence exacte" value={orND(lic?.name)} note={lic?.spdx && lic.spdx !== lic.name ? `Identifiant : ${lic.spdx}` : null} />
          <Row label="Texte de la licence"
            value={lic?.url ? <a className="text-blue-300 underline" href={lic.url} target="_blank" rel="noreferrer noopener">{lic.url}</a> : ND} />
          <Row label="Utilisation commerciale" value={commercialLabel[lic?.commercialUse ?? 'unknown']} />
          <Row label="Conditions citées dans la licence" value={<Quotes items={d.licenseExcerpts} />}
            note={d.licenseExcerpts ? 'Phrases du texte de licence officiel (extraits : lire le texte complet avant toute commercialisation)' : null} />
        </Section>

        <Section title="Statut et tarification">
          <Row label="Statut d'installation" value={entry.installationStatus} />
          <Row label="Statut de déploiement" value={entry.deploymentStatus} />
          <Row label="Prix" value={price.length ? price.join(' · ') : 'Tarif non configuré'}
            note={price.length ? null : "Le prix est défini par l'administrateur."} />
        </Section>
      </div>
    </div>
  );
}
