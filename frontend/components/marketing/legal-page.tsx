import { Notice } from '@/components/ui/states';

export interface LegalSection {
  title: string;
  paragraphs: string[];
}

export function LegalPage({
  title,
  intro,
  sections,
}: {
  title: string;
  intro: string;
  sections: LegalSection[];
}) {
  return (
    <div className="mx-auto max-w-3xl px-4 py-14 sm:px-6">
      <h1 className="text-3xl font-bold text-white">{title}</h1>
      <p className="mt-3 text-slate-400">{intro}</p>
      <div className="mt-6">
        <Notice tone="warning" title="Version préliminaire">
          Ce texte est un document de travail rédigé pour la phase de développement. Il doit être relu et
          validé par un conseil juridique avant l'ouverture publique de la plateforme.
        </Notice>
      </div>
      <div className="mt-8 space-y-8">
        {sections.map((section, index) => (
          <section key={section.title}>
            <h2 className="text-lg font-semibold text-white">
              {index + 1}. {section.title}
            </h2>
            <div className="mt-2 space-y-3">
              {section.paragraphs.map((p) => (
                <p key={p} className="leading-relaxed text-slate-300">
                  {p}
                </p>
              ))}
            </div>
          </section>
        ))}
      </div>
    </div>
  );
}
