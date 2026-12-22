'use client';

import { useEffect, useState, type ReactNode } from 'react';
import Link from 'next/link';
import { usePathname, useRouter } from 'next/navigation';
import { FlaskConical, LogOut, Menu, PanelLeftClose, PanelLeftOpen, ShieldAlert } from 'lucide-react';
import { USE_MOCKS } from '@/config/api';
import { useService } from '@/hooks/use-service';
import { getCurrentUser, logout } from '@/services/auth';
import { Sidebar, type ShellVariant } from './sidebar';

export function AppShell({ variant, children }: { variant: ShellVariant; children: ReactNode }) {
  const pathname = usePathname();
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const router = useRouter();
  const { data: user, error } = useService(getCurrentUser, 'me');
  const notAdmin = variant === 'admin' && !!user && user.role !== 'admin';

  // Session absente ou expirée : retour à la connexion (le backend reste seul juge des accès).
  useEffect(() => {
    if (!USE_MOCKS && error && /authentification|401/i.test(error)) router.replace('/login');
  }, [error, router]);

  const onLogout = async () => {
    try {
      await logout();
    } finally {
      router.replace('/login');
    }
  };

  useEffect(() => {
    setMobileOpen(false);
  }, [pathname]);

  const initials = (user?.name ?? '?')
    .split(' ')
    .map((part) => part[0])
    .join('')
    .slice(0, 2)
    .toUpperCase();

  return (
    <div className="min-h-screen lg:flex">
      <Sidebar
        variant={variant}
        collapsed={collapsed}
        mobileOpen={mobileOpen}
        onCloseMobile={() => setMobileOpen(false)}
      />

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-20 flex h-16 items-center justify-between gap-3 border-b border-ink-600 bg-ink-950/85 px-4 backdrop-blur-xl sm:px-6">
          <div className="flex items-center gap-1">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              aria-label="Ouvrir la navigation"
              className="rounded-lg p-2 text-slate-300 hover:bg-ink-700 lg:hidden"
            >
              <Menu className="h-5 w-5" />
            </button>
            <button
              type="button"
              onClick={() => setCollapsed((v) => !v)}
              aria-label={collapsed ? 'Déployer la barre latérale' : 'Réduire la barre latérale'}
              className="hidden rounded-lg p-2 text-slate-400 hover:bg-ink-700 hover:text-white lg:block"
            >
              {collapsed ? <PanelLeftOpen className="h-5 w-5" /> : <PanelLeftClose className="h-5 w-5" />}
            </button>
          </div>

          <div className="flex items-center gap-3">
            {variant === 'admin' && (
              <span className="hidden rounded-full border border-violet-500/30 bg-violet-500/10 px-2.5 py-1 text-xs font-medium text-violet-300 sm:inline">
                Mode administrateur
              </span>
            )}
            <Link
              href="/dashboard/settings"
              className="flex items-center gap-2.5 rounded-lg px-2 py-1.5 hover:bg-ink-700"
              aria-label="Paramètres du compte"
            >
              <span className="flex h-8 w-8 items-center justify-center rounded-full bg-brand-gradient text-xs font-semibold text-white">
                {initials}
              </span>
              <span className="hidden text-left sm:block">
                <span className="block text-sm font-medium leading-tight text-white">{user?.name ?? '…'}</span>
                <span className="block text-xs leading-tight text-slate-500">{user?.email ?? ''}</span>
              </span>
            </Link>
            {!USE_MOCKS && (
              <button
                type="button"
                onClick={() => void onLogout()}
                aria-label="Se déconnecter"
                className="rounded-lg p-2 text-slate-400 hover:bg-ink-700 hover:text-white"
              >
                <LogOut className="h-5 w-5" />
              </button>
            )}
          </div>
        </header>

        {USE_MOCKS && (
          <div className="flex items-start gap-2 border-b border-amber-500/20 bg-amber-500/5 px-4 py-2 text-xs text-amber-200 sm:px-6">
            <FlaskConical className="mt-0.5 h-4 w-4 shrink-0" aria-hidden />
            <p>
              <strong>Mode démonstration.</strong> Les données affichées sont fictives et aucune action n'est
              envoyée à un serveur : le backend n'est pas encore connecté.
            </p>
          </div>
        )}
        {variant === 'admin' && (
          <div className="flex items-start gap-2 border-b border-violet-500/20 bg-violet-500/5 px-4 py-2 text-xs text-violet-200 sm:px-6">
            <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" aria-hidden />
            <p>
              Cette interface ne protège aucun accès : le contrôle du rôle administrateur doit être
              appliqué par le backend sur chaque route <code className="font-mono">/api/v1/admin/*</code>.
            </p>
          </div>
        )}

        <main className="min-w-0 flex-1 p-4 sm:p-6 lg:p-8">
          {notAdmin ? (
            <p className="text-sm text-slate-300">Accès réservé aux administrateurs.</p>
          ) : (
            children
          )}
        </main>
      </div>
    </div>
  );
}
