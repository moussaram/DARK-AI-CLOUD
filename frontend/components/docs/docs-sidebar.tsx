'use client';

import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { docSections } from '@/content/docs';
import { cn } from '@/lib/utils';

export function DocsSidebar() {
  const pathname = usePathname();
  return (
    <nav
      aria-label="Sections de la documentation"
      className="flex gap-1 overflow-x-auto pb-2 lg:sticky lg:top-24 lg:flex-col lg:overflow-visible lg:pb-0"
    >
      {docSections.map((section) => {
        const active = pathname === `/docs/${section.slug}`;
        return (
          <Link
            key={section.slug}
            href={`/docs/${section.slug}`}
            aria-current={active ? 'page' : undefined}
            className={cn(
              'shrink-0 whitespace-nowrap rounded-lg px-3 py-2 text-sm transition',
              active ? 'bg-blue-500/10 font-medium text-white ring-1 ring-inset ring-blue-500/30' : 'text-slate-400 hover:bg-ink-700 hover:text-white',
            )}
          >
            {section.title}
          </Link>
        );
      })}
    </nav>
  );
}
