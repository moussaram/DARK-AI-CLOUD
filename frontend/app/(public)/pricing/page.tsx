import type { Metadata } from 'next';
import Link from 'next/link';
import { PricingTable } from '@/components/marketing/pricing-table';
import { PrinciplesGrid } from '@/components/marketing/sections';
import { buttonClasses } from '@/components/ui/button';

export const metadata: Metadata = { title: 'Tarification' };

export default function PricingPage() {
  return (
    <div className="mx-auto max-w-7xl px-4 py-14 sm:px-6 lg:px-8">
      <div className="mx-auto mb-10 max-w-2xl text-center">
        <h1 className="text-4xl font-bold tracking-tight text-white">Tarification</h1>
        <p className="mt-3 text-slate-400">
          Payez uniquement ce que vous consommez, avec un suivi transparent de chaque dépense.
        </p>
      </div>
      <PrinciplesGrid />
      <div className="mt-14">
        <PricingTable />
      </div>
      <div className="mt-10 text-center">
        <Link href="/register" className={buttonClasses('primary', 'lg')}>
          Créer un compte
        </Link>
      </div>
    </div>
  );
}
