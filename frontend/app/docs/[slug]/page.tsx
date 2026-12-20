import Link from 'next/link';
import { notFound } from 'next/navigation';
import { ArrowLeft, ArrowRight } from 'lucide-react';
import { DocBlocks } from '@/components/docs/doc-blocks';
import { docSections, getDocSection } from '@/content/docs';

export function generateStaticParams() {
  return docSections.map((section) => ({ slug: section.slug }));
}

export async function generateMetadata({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  const section = getDocSection(slug);
  return { title: section ? `${section.title} — Documentation` : 'Documentation' };
}

export default async function DocPage({ params }: { params: Promise<{ slug: string }> }) {
  const { slug } = await params;
  const section = getDocSection(slug);
  if (!section) notFound();

  const index = docSections.findIndex((s) => s.slug === slug);
  const previous = docSections[index - 1];
  const next = docSections[index + 1];

  return (
    <article>
      <p className="text-xs font-medium uppercase tracking-widest text-blue-300">Documentation développeur</p>
      <h1 className="mt-2 text-3xl font-bold text-white">{section.title}</h1>
      <p className="mt-2 text-slate-400">{section.summary}</p>
      <p className="mt-4 rounded-lg border border-amber-500/20 bg-amber-500/5 px-3 py-2 text-xs text-amber-200">
        Contrat prévisionnel : les routes et formats décrits ici seront validés lors du développement du backend.
      </p>

      <div className="mt-8">
        <DocBlocks blocks={section.blocks} />
      </div>

      <nav aria-label="Navigation entre sections" className="mt-12 grid gap-3 border-t border-ink-600 pt-6 sm:grid-cols-2">
        {previous ? (
          <Link
            href={`/docs/${previous.slug}`}
            className="flex items-center gap-2 rounded-lg border border-ink-600 px-4 py-3 text-sm text-slate-300 hover:border-ink-500 hover:text-white"
          >
            <ArrowLeft className="h-4 w-4" aria-hidden /> {previous.title}
          </Link>
        ) : (
          <span />
        )}
        {next && (
          <Link
            href={`/docs/${next.slug}`}
            className="flex items-center justify-end gap-2 rounded-lg border border-ink-600 px-4 py-3 text-sm text-slate-300 hover:border-ink-500 hover:text-white"
          >
            {next.title} <ArrowRight className="h-4 w-4" aria-hidden />
          </Link>
        )}
      </nav>
    </article>
  );
}
