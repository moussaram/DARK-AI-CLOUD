import Link from 'next/link';
import { buttonClasses } from '@/components/ui/button';
import { Logo } from '@/components/ui/logo';

export default function NotFound() {
  return (
    <main className="flex min-h-screen flex-col items-center justify-center gap-6 bg-hero-glow px-6 text-center">
      <Logo />
      <p className="text-gradient text-6xl font-bold">404</p>
      <div>
        <h1 className="text-xl font-semibold text-white">Page introuvable</h1>
        <p className="mt-2 text-sm text-slate-400">La page demandée n'existe pas ou a été déplacée.</p>
      </div>
      <div className="flex flex-wrap justify-center gap-3">
        <Link href="/" className={buttonClasses('primary')}>
          Retour à l'accueil
        </Link>
        <Link href="/docs" className={buttonClasses('secondary')}>
          Documentation
        </Link>
      </div>
    </main>
  );
}
