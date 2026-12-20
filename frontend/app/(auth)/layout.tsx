import type { ReactNode } from 'react';
import { Logo } from '@/components/ui/logo';

export default function AuthLayout({ children }: { children: ReactNode }) {
  return (
    <div className="grid min-h-screen lg:grid-cols-2">
      <aside className="relative hidden flex-col justify-between overflow-hidden border-r border-ink-600 bg-ink-900 p-10 lg:flex">
        <div className="pointer-events-none absolute inset-0 bg-hero-glow" />
        <div className="pointer-events-none absolute inset-0 bg-grid opacity-60 [mask-image:radial-gradient(70%_60%_at_30%_30%,black,transparent)]" />
        <div className="relative">
          <Logo />
        </div>
        <div className="relative max-w-md">
          <h2 className="text-3xl font-bold leading-tight text-white">
            Une seule API pour <span className="text-gradient">tous vos modèles IA</span>.
          </h2>
          <p className="mt-4 text-slate-400">
            Texte, code, image et vidéo : intégrez, suivez votre consommation et gérez vos clés depuis un seul espace.
          </p>
        </div>
        <p className="relative text-xs text-slate-500">© DARK AI CLOUD</p>
      </aside>

      <main className="flex items-center justify-center px-4 py-10 sm:px-8">
        <div className="w-full max-w-md">
          <div className="mb-8 lg:hidden">
            <Logo />
          </div>
          {children}
        </div>
      </main>
    </div>
  );
}
