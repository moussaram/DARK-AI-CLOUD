import type { Metadata } from 'next';
import type { ReactNode } from 'react';
import { DocsSidebar } from '@/components/docs/docs-sidebar';
import { Footer } from '@/components/layout/footer';
import { PublicNavbar } from '@/components/layout/public-navbar';

export const metadata: Metadata = { title: 'Documentation' };

export default function DocsLayout({ children }: { children: ReactNode }) {
  return (
    <>
      <PublicNavbar />
      <div className="mx-auto grid max-w-7xl gap-8 px-4 py-10 sm:px-6 lg:grid-cols-[220px_minmax(0,1fr)] lg:px-8">
        <aside>
          <DocsSidebar />
        </aside>
        <main className="min-w-0">{children}</main>
      </div>
      <Footer />
    </>
  );
}
