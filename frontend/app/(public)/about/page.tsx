import type { Metadata } from 'next';
import Link from 'next/link';
import { buttonClasses } from '@/components/ui/button';
import { Card } from '@/components/ui/card';
import { Notice } from '@/components/ui/states';

export const metadata: Metadata = { title: 'À propos' };

const principles = [
  {
    title: 'Une infrastructure propriétaire',
    text: "Les modèles sont destinés à être hébergés et exploités sur notre propre infrastructure, sans dépendre d'API tierces payantes.",
  },
  {
    title: 'Pensé pour les développeurs',
    text: 'Une API unique, une documentation claire et des clés nommées par projet pour intégrer rapidement chaque modèle.',
  },
  {
    title: 'Transparence',
    text: "Consommation détaillée, crédits visibles et historique de facturation : vous savez toujours ce que vous dépensez.",
  },
];

export default function AboutPage() {
  return (
    <div className="mx-auto max-w-4xl px-4 py-14 sm:px-6">
      <h1 className="text-4xl font-bold tracking-tight text-white">À propos de DARK AI CLOUD</h1>
      <p className="mt-4 text-lg leading-relaxed text-slate-400">
        DARK AI CLOUD est une plateforme de commercialisation de modèles d'intelligence artificielle. Elle
        permet aux développeurs, startups et entreprises d'accéder à des modèles de texte, de code, d'image et
        de vidéo à travers des API Keys, avec un paiement par crédits et une facturation à la consommation.
      </p>

      <div className="mt-10 grid gap-4 md:grid-cols-3">
        {principles.map((item) => (
          <Card key={item.title} className="p-6">
            <h2 className="text-base font-semibold text-white">{item.title}</h2>
            <p className="mt-2 text-sm leading-relaxed text-slate-400">{item.text}</p>
          </Card>
        ))}
      </div>

      <div className="mt-10">
        <Notice tone="info" title="État d'avancement">
          La plateforme est en cours de construction. L'interface que vous consultez est prête à être connectée
          au backend et aux moteurs d'inférence, qui sont développés séparément. Les modèles du catalogue ne
          sont pas encore déployés.
        </Notice>
      </div>

      <div className="mt-10 flex flex-wrap gap-3">
        <Link href="/models" className={buttonClasses('primary', 'lg')}>
          Explorer les modèles
        </Link>
        <Link href="/contact" className={buttonClasses('secondary', 'lg')}>
          Nous contacter
        </Link>
      </div>
    </div>
  );
}
