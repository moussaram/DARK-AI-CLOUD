import Link from 'next/link';
import { cn } from '@/lib/utils';

// Symbole : un hexagone (infrastructure) autour d'un nœud central relié à trois points (API / modèles).
export function LogoMark({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 32 32" fill="none" className={cn('h-8 w-8', className)} aria-hidden>
      <defs>
        <linearGradient id="dac-logo-gradient" x1="3" y1="2" x2="29" y2="30" gradientUnits="userSpaceOnUse">
          <stop stopColor="#3b82f6" />
          <stop offset="1" stopColor="#8b5cf6" />
        </linearGradient>
      </defs>
      <path
        d="M16 2.5 28 9.25v13.5L16 29.5 4 22.75V9.25L16 2.5Z"
        stroke="url(#dac-logo-gradient)"
        strokeWidth="1.6"
        fill="rgba(59,130,246,0.08)"
      />
      <path
        d="M16 14V8.5M18.2 17.3l4.8 2.8M13.8 17.3 9 20.1"
        stroke="url(#dac-logo-gradient)"
        strokeWidth="1.5"
        strokeLinecap="round"
      />
      <circle cx="16" cy="16" r="3" fill="url(#dac-logo-gradient)" />
      <circle cx="16" cy="7.5" r="1.6" fill="#60a5fa" />
      <circle cx="23.8" cy="20.5" r="1.6" fill="#a78bfa" />
      <circle cx="8.2" cy="20.5" r="1.6" fill="#a78bfa" />
    </svg>
  );
}

export function Logo({
  href = '/',
  showText = true,
  className,
}: {
  href?: string;
  showText?: boolean;
  className?: string;
}) {
  return (
    <Link href={href} className={cn('flex items-center gap-2.5', className)} aria-label="DARK AI CLOUD — accueil">
      <LogoMark />
      {showText && (
        <span className="whitespace-nowrap text-[15px] font-bold tracking-[0.14em] text-white">
          DARK <span className="text-gradient">AI</span> CLOUD
        </span>
      )}
    </Link>
  );
}
