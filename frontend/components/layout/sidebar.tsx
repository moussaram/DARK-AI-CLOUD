'use client';

import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { ArrowLeftRight, Globe, X } from 'lucide-react';
import { adminNav, userNav } from '@/config/navigation';
import { cn } from '@/lib/utils';
import { Logo, LogoMark } from '@/components/ui/logo';

export type ShellVariant = 'user' | 'admin';

export function Sidebar({
  variant,
  collapsed,
  mobileOpen,
  onCloseMobile,
}: {
  variant: ShellVariant;
  collapsed: boolean;
  mobileOpen: boolean;
  onCloseMobile: () => void;
}) {
  const pathname = usePathname();
  const items = variant === 'admin' ? adminNav : userNav;
  const hideLabel = collapsed ? 'lg:hidden' : '';

  const isActive = (href: string, exact?: boolean) =>
    exact ? pathname === href : pathname === href || pathname.startsWith(`${href}/`);

  const switchTarget =
    variant === 'admin'
      ? { href: '/dashboard', label: "Espace client", icon: ArrowLeftRight }
      : { href: '/admin', label: 'Espace administrateur', icon: ArrowLeftRight };

  return (
    <>
      {mobileOpen && (
        <div
          className="fixed inset-0 z-30 bg-black/60 backdrop-blur-sm lg:hidden"
          onClick={onCloseMobile}
          aria-hidden
        />
      )}
      <aside
        aria-label="Navigation latérale"
        className={cn(
          'fixed inset-y-0 left-0 z-40 flex w-64 flex-col border-r border-ink-600 bg-ink-900 transition-transform duration-200',
          'lg:sticky lg:top-0 lg:h-screen lg:translate-x-0 lg:transition-[width]',
          collapsed ? 'lg:w-[72px]' : 'lg:w-64',
          mobileOpen ? 'translate-x-0' : '-translate-x-full',
        )}
      >
        <div className="flex h-16 shrink-0 items-center justify-between border-b border-ink-600 px-4">
          <div className="hidden lg:block">
            {collapsed ? <LogoMark /> : <Logo href={variant === 'admin' ? '/admin' : '/dashboard'} />}
          </div>
          <div className="lg:hidden">
            <Logo href={variant === 'admin' ? '/admin' : '/dashboard'} />
          </div>
          <button
            type="button"
            onClick={onCloseMobile}
            className="rounded-md p-1.5 text-slate-400 hover:bg-ink-700 hover:text-white lg:hidden"
            aria-label="Fermer la navigation"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {variant === 'admin' && (
          <p className={cn('px-5 pt-4 text-[11px] font-semibold uppercase tracking-widest text-violet-300', hideLabel)}>
            Administration
          </p>
        )}

        <nav className="flex-1 space-y-1 overflow-y-auto p-3" aria-label="Menu">
          {items.map((item) => {
            const active = isActive(item.href, item.exact);
            return (
              <Link
                key={item.href}
                href={item.href}
                title={item.label}
                aria-current={active ? 'page' : undefined}
                className={cn(
                  'flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition',
                  collapsed && 'lg:justify-center lg:px-0',
                  active
                    ? 'bg-blue-500/10 text-white ring-1 ring-inset ring-blue-500/30'
                    : 'text-slate-400 hover:bg-ink-700 hover:text-white',
                )}
              >
                <item.icon className={cn('h-[18px] w-[18px] shrink-0', active && 'text-blue-400')} aria-hidden />
                <span className={hideLabel}>{item.label}</span>
              </Link>
            );
          })}
        </nav>

        <div className="space-y-1 border-t border-ink-600 p-3">
          <Link
            href={switchTarget.href}
            title={switchTarget.label}
            className={cn(
              'flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm text-slate-400 hover:bg-ink-700 hover:text-white',
              collapsed && 'lg:justify-center lg:px-0',
            )}
          >
            <switchTarget.icon className="h-[18px] w-[18px] shrink-0" aria-hidden />
            <span className={hideLabel}>{switchTarget.label}</span>
          </Link>
          <Link
            href="/"
            title="Site public"
            className={cn(
              'flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm text-slate-400 hover:bg-ink-700 hover:text-white',
              collapsed && 'lg:justify-center lg:px-0',
            )}
          >
            <Globe className="h-[18px] w-[18px] shrink-0" aria-hidden />
            <span className={hideLabel}>Site public</span>
          </Link>
        </div>
      </aside>
    </>
  );
}
