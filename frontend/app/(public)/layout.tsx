import type { ReactNode } from 'react';
import { Footer } from '@/components/layout/footer';
import { PublicNavbar } from '@/components/layout/public-navbar';

export default function PublicLayout({ children }: { children: ReactNode }) {
  return (
    <>
      <PublicNavbar />
      <main>{children}</main>
      <Footer />
    </>
  );
}
