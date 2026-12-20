import type { ReactNode } from 'react';
import Link from 'next/link';
import {
  ArrowRight,
  BookOpen,
  Boxes,
  KeyRound,
  LineChart,
  Plug,
  Receipt,
  Rocket,
  UserPlus,
  type LucideIcon,
} from 'lucide-react';
import { billingPrinciples } from '@/config/pricing';
import { categoryMeta } from '@/config/site';
import type { ModelCategory } from '@/types';
import { buttonClasses } from '@/components/ui/button';
import { Card } from '@/components/ui/card';
import { CategoryIcon } from '@/components/models/category';
import { HeroIllustration } from './hero-illustration';

export function Section({
  id,
  title,
  subtitle,
  children,
}: {
  id?: string;
  title: string;
  subtitle?: string;
  children: ReactNode;
}) {
  return (
    <section id={id} className="mx-auto max-w-7xl px-4 py-16 sm:px-6 lg:px-8 lg:py-20">
      <div className="mx-auto mb-10 max-w-2xl text-center">
        <h2 className="text-3xl font-bold tracking-tight text-white sm:text-4xl">{title}</h2>
        {subtitle && <p className="mt-3 text-base text-slate-400">{subtitle}</p>}
      </div>
      {children}
    </section>
  );
}

export function Hero() {
  return (
    <div className="relative overflow-hidden bg-hero-glow">
      <div className="pointer-events-none absolute inset-0 bg-grid [mask-image:radial-gradient(60%_60%_at_50%_30%,black,transparent)]" />
      <div className="relative mx-auto grid max-w-7xl items-center gap-12 px-4 py-16 sm:px-6 lg:grid-cols-2 lg:px-8 lg:py-24">
        <div>
          <p className="mb-4 inline-flex items-center gap-2 rounded-full border border-ink-500 bg-ink-800/70 px-3 py-1 text-xs font-medium text-blue-300">
            <span className="h-1.5 w-1.5 rounded-full bg-blue-400" aria-hidden /> Infrastructure IA pour développeurs
          </p>
          <h1 className="text-4xl font-bold leading-[1.1] tracking-tight text-white sm:text-5xl lg:text-6xl">
            L'intelligence artificielle. <span className="text-gradient">Une seule API.</span> Des possibilités
            infinies.
          </h1>
          <p className="mt-6 max-w-xl text-lg leading-relaxed text-slate-400">
            Accédez à une infrastructure de modèles IA conçue pour les développeurs. Générez du texte, écrivez
            du code, créez des images et produisez des vidéos grâce à une API unique.
          </p>
          <div className="mt-8 flex flex-col gap-3 sm:flex-row">
            <Link href="/models" className={buttonClasses('primary', 'lg')}>
              Explorer les modèles <ArrowRight className="h-4 w-4" aria-hidden />
            </Link>
            <Link href="/register" className={buttonClasses('secondary', 'lg')}>
              Commencer gratuitement
            </Link>
          </div>
        </div>
        <div className="mx-auto w-full max-w-xl">
          <HeroIllustration />
        </div>
      </div>
    </div>
  );
}

const categoryOrder: ModelCategory[] = ['text', 'code', 'image', 'video'];

function CategoryVisual({ category }: { category: ModelCategory }) {
  if (category === 'text')
    return (
      <div className="space-y-1.5" aria-hidden>
        <div className="h-1.5 w-full rounded bg-blue-400/40" />
        <div className="h-1.5 w-4/5 rounded bg-blue-400/25" />
        <div className="h-1.5 w-3/5 rounded bg-blue-400/15" />
      </div>
    );
  if (category === 'code')
    return (
      <div className="font-mono text-[11px] leading-5 text-violet-300/80" aria-hidden>
        <p>
          <span className="text-slate-500">1</span> {'const ai = await api()'}
        </p>
        <p>
          <span className="text-slate-500">2</span> {'ai.code("tests")'}
        </p>
      </div>
    );
  if (category === 'image')
    return (
      <div className="grid grid-cols-3 gap-1.5" aria-hidden>
        <div className="h-9 rounded bg-cyan-400/30" />
        <div className="h-9 rounded bg-cyan-400/15" />
        <div className="h-9 rounded bg-cyan-400/25" />
      </div>
    );
  return (
    <div className="flex items-center gap-2" aria-hidden>
      <div className="h-1.5 flex-1 rounded bg-fuchsia-400/20">
        <div className="h-1.5 w-2/3 rounded bg-fuchsia-400/60" />
      </div>
      <span className="text-[10px] text-fuchsia-300/80">0:05</span>
    </div>
  );
}

export function CategoriesSection() {
  return (
    <Section
      title="Quatre familles de modèles, une seule plateforme"
      subtitle="Choisissez la catégorie adaptée à votre cas d'usage et passez de l'une à l'autre sans changer d'intégration."
    >
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {categoryOrder.map((category) => (
          <Link key={category} href={`/models?category=${category}`} className="group">
            <Card className="flex h-full flex-col p-6 transition group-hover:border-ink-500 group-hover:shadow-glow">
              <CategoryIcon category={category} className="h-12 w-12" />
              <h3 className="mt-5 text-lg font-semibold uppercase tracking-wide text-white">
                {categoryMeta[category].label}
              </h3>
              <p className="mt-2 flex-1 text-sm leading-relaxed text-slate-400">
                {categoryMeta[category].description}
              </p>
              <div className="mt-5 rounded-lg border border-ink-600 bg-ink-900 p-3">
                <CategoryVisual category={category} />
              </div>
              <span className="mt-4 inline-flex items-center gap-1 text-sm font-medium text-blue-300">
                Voir les modèles <ArrowRight className="h-4 w-4 transition group-hover:translate-x-0.5" aria-hidden />
              </span>
            </Card>
          </Link>
        ))}
      </div>
    </Section>
  );
}

const benefits: { title: string; description: string; icon: LucideIcon }[] = [
  {
    title: 'Une API unifiée',
    description: "Un seul format de requête et une seule authentification pour le texte, le code, l'image et la vidéo.",
    icon: Plug,
  },
  {
    title: 'Des modèles spécialisés',
    description: "Chaque catégorie dispose de modèles pensés pour son usage, plutôt qu'un modèle unique pour tout.",
    icon: Boxes,
  },
  {
    title: 'Une facturation transparente',
    description: 'Crédits prépayés et facturation à la consommation, avec le détail de chaque opération.',
    icon: Receipt,
  },
  {
    title: 'Des API Keys personnalisées',
    description: 'Créez plusieurs clés nommées par projet, suivez leur usage et révoquez-les à tout moment.',
    icon: KeyRound,
  },
  {
    title: 'Une documentation développeur',
    description: 'Guides de démarrage, référence des endpoints et exemples en cURL, Python et JavaScript.',
    icon: BookOpen,
  },
  {
    title: 'Un suivi de consommation',
    description: 'Tableaux de bord par jour, par modèle et par catégorie pour garder la maîtrise de vos coûts.',
    icon: LineChart,
  },
];

export function BenefitsSection() {
  return (
    <Section title="Conçu pour les développeurs" subtitle="Tout ce qu'il faut pour intégrer l'IA dans vos produits.">
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {benefits.map((benefit) => (
          <Card key={benefit.title} className="p-6">
            <div className="inline-flex rounded-lg border border-ink-500 bg-blue-500/10 p-2.5 text-blue-300">
              <benefit.icon className="h-5 w-5" aria-hidden />
            </div>
            <h3 className="mt-4 text-base font-semibold text-white">{benefit.title}</h3>
            <p className="mt-2 text-sm leading-relaxed text-slate-400">{benefit.description}</p>
          </Card>
        ))}
      </div>
    </Section>
  );
}

const steps: { title: string; description: string; icon: LucideIcon }[] = [
  { title: 'Créer un compte', description: 'Inscrivez-vous et accédez à votre espace développeur.', icon: UserPlus },
  { title: 'Choisir un modèle IA', description: 'Parcourez le catalogue et sélectionnez le modèle adapté.', icon: Boxes },
  { title: 'Générer une API Key', description: 'Créez une clé dédiée à votre projet depuis le tableau de bord.', icon: KeyRound },
  { title: 'Intégrer le modèle', description: "Appelez l'API depuis votre application grâce à la documentation.", icon: Rocket },
];

export function HowItWorksSection() {
  return (
    <Section title="Comment ça marche" subtitle="De l'inscription à la première requête en quatre étapes.">
      <ol className="grid gap-4 md:grid-cols-2 lg:grid-cols-4">
        {steps.map((step, index) => (
          <li key={step.title}>
            <Card className="relative h-full p-6">
              <span className="text-gradient text-4xl font-bold">{String(index + 1).padStart(2, '0')}</span>
              <step.icon className="mt-4 h-5 w-5 text-blue-300" aria-hidden />
              <h3 className="mt-3 text-base font-semibold text-white">{step.title}</h3>
              <p className="mt-2 text-sm leading-relaxed text-slate-400">{step.description}</p>
            </Card>
          </li>
        ))}
      </ol>
    </Section>
  );
}

export function PrinciplesGrid() {
  return (
    <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
      {billingPrinciples.map((item) => (
        <Card key={item.title} className="p-6">
          <div className="inline-flex rounded-lg border border-ink-500 bg-violet-500/10 p-2.5 text-violet-300">
            <item.icon className="h-5 w-5" aria-hidden />
          </div>
          <h3 className="mt-4 text-base font-semibold text-white">{item.title}</h3>
          <p className="mt-2 text-sm leading-relaxed text-slate-400">{item.description}</p>
        </Card>
      ))}
    </div>
  );
}

export function PricingTeaserSection() {
  return (
    <Section
      title="Une tarification simple et transparente"
      subtitle="Les tarifs de chaque modèle seront publiés dès l'ouverture de la plateforme."
    >
      <PrinciplesGrid />
      <div className="mt-8 text-center">
        <Link href="/pricing" className={buttonClasses('secondary', 'md')}>
          Voir la tarification
        </Link>
      </div>
    </Section>
  );
}

export function CtaSection() {
  return (
    <section className="mx-auto max-w-7xl px-4 pb-20 sm:px-6 lg:px-8">
      <div className="relative overflow-hidden rounded-2xl border border-ink-500 bg-ink-800 px-6 py-12 text-center sm:px-12">
        <div className="pointer-events-none absolute inset-0 bg-hero-glow" />
        <div className="relative">
          <h2 className="text-2xl font-bold text-white sm:text-3xl">Prêt à intégrer l'IA dans votre produit ?</h2>
          <p className="mx-auto mt-3 max-w-xl text-slate-400">
            Créez votre compte, explorez le catalogue et consultez la documentation pour préparer votre intégration.
          </p>
          <div className="mt-7 flex flex-col justify-center gap-3 sm:flex-row">
            <Link href="/register" className={buttonClasses('primary', 'lg')}>
              Créer un compte
            </Link>
            <Link href="/docs" className={buttonClasses('secondary', 'lg')}>
              Lire la documentation
            </Link>
          </div>
        </div>
      </div>
    </section>
  );
}
