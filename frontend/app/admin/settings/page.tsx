'use client';

import { useState, type FormEvent } from 'react';
import { reportActionError } from '@/lib/notify';
import { savePlatformSettings } from '@/services/admin';
import { Button } from '@/components/ui/button';
import { Card, CardBody, CardHeader } from '@/components/ui/card';
import { Field, Input, Switch } from '@/components/ui/form';
import { Notice, PageHeader } from '@/components/ui/states';
import { useToast } from '@/components/ui/toast';

export default function AdminSettingsPage() {
  const { push } = useToast();
  const [registrations, setRegistrations] = useState(true);
  const [maintenance, setMaintenance] = useState(false);
  const [lowBalance, setLowBalance] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);

  const onSubmit = async (event: FormEvent) => {
    event.preventDefault();
    if (lowBalance.trim() !== '' && (!Number.isFinite(Number(lowBalance)) || Number(lowBalance) < 0)) {
      setError('Valeur positive attendue.');
      return;
    }
    setError(null);
    setSaving(true);
    try {
      await savePlatformSettings({
        registrationsOpen: registrations,
        maintenanceMode: maintenance,
        lowBalanceThreshold: lowBalance.trim() === '' ? 0 : Number(lowBalance),
      });
      push({ title: 'Paramètres enregistrés', variant: 'success' });
    } catch (e) {
      reportActionError(push, e, 'Enregistrement des paramètres');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div>
      <PageHeader title="Settings" description="Paramètres généraux de la plateforme." />
      <div className="mb-6">
        <Notice tone="info">
          Ces paramètres sont transmis au backend à l'enregistrement. Aucune valeur n'est stockée dans le navigateur.
        </Notice>
      </div>
      <Card className="max-w-2xl">
        <CardHeader title="Plateforme" />
        <CardBody>
          <form onSubmit={onSubmit} noValidate className="space-y-5">
            <Switch id="s-reg" label="Inscriptions ouvertes" checked={registrations} onChange={setRegistrations} />
            <Switch id="s-maint" label="Mode maintenance" checked={maintenance} onChange={setMaintenance} />
            <Field label="Seuil d'alerte de solde faible (crédits)" htmlFor="s-low" error={error}>
              <Input id="s-low" inputMode="numeric" value={lowBalance} onChange={(e) => { setLowBalance(e.target.value); setError(null); }} invalid={Boolean(error)} />
            </Field>
            <Button type="submit" loading={saving}>Enregistrer</Button>
          </form>
        </CardBody>
      </Card>
    </div>
  );
}
