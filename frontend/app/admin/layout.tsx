import type { Metadata } from 'next';
import type { ReactNode } from 'react';
import { AppShell } from '@/components/layout/app-shell';

export const metadata: Metadata = { title: 'Administration' };

export default function AdminLayout({ children }: { children: ReactNode }) {
  return <AppShell variant="admin">{children}</AppShell>;
}
