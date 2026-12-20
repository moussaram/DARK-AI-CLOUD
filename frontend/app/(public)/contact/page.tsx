import type { Metadata } from 'next';
import { ContactForm } from '@/components/marketing/contact-form';
import { Card, CardBody } from '@/components/ui/card';

export const metadata: Metadata = { title: 'Contact' };

export default function ContactPage() {
  return (
    <div className="mx-auto max-w-2xl px-4 py-14 sm:px-6">
      <h1 className="text-4xl font-bold tracking-tight text-white">Contact</h1>
      <p className="mt-3 text-slate-400">
        Une question sur la plateforme, les modèles ou la tarification ? Écrivez-nous.
      </p>
      <Card className="mt-8">
        <CardBody className="sm:p-7">
          <ContactForm />
        </CardBody>
      </Card>
    </div>
  );
}
