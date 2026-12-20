import type { Metadata } from 'next';
import type { ReactNode } from 'react';
import { AppShell } from '@/components/layout/app-shell';

export const metadata: Metadata = { title: 'Espace client' };

export default function DashboardLayout({ children }: { children: ReactNode }) {
  return <AppShell variant="user">{children}</AppShell>;
}
