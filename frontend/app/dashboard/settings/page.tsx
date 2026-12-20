'use client';

import { useEffect, useState, type FormEvent } from 'react';
import { useService } from '@/hooks/use-service';
import { reportActionError } from '@/lib/notify';
import { validateConfirm, validateEmail, validateName, validatePassword } from '@/lib/validation';
import { changePassword, deleteAccount, updatePreferences, updateProfile } from '@/services/account';
import { getCurrentUser } from '@/services/auth';
import { PasswordInput } from '@/components/forms/password-input';
import { Button } from '@/components/ui/button';
import { Card, CardBody, CardHeader } from '@/components/ui/card';
import { Field, Input, Select, Switch } from '@/components/ui/form';
import { Modal } from '@/components/ui/modal';
import { Segmented } from '@/components/ui/segmented';
import { ErrorState, Notice, PageHeader, Skeleton } from '@/components/ui/states';
import { useToast } from '@/components/ui/toast';

type Tab = 'profile' | 'email' | 'password' | 'preferences' | 'notifications' | 'security' | 'danger';

const tabs: { value: Tab; label: string }[] = [
  { value: 'profile', label: 'Profil' },
  { value: 'email', label: 'E-mail' },
  { value: 'password', label: 'Mot de passe' },
  { value: 'preferences', label: 'Préférences' },
  { value: 'notifications', label: 'Notifications' },
  { value: 'security', label: 'Sécurité' },
  { value: 'danger', label: 'Suppression' },
];

export default function SettingsPage() {
  const { data: user, source, loading, error, reload } = useService(getCurrentUser, 'me-settings');
  const { push } = useToast();
  const [tab, setTab] = useState<Tab>('profile');

  const [name, setName] = useState('');
  const [company, setCompany] = useState('');
  const [email, setEmail] = useState('');
  const [errors, setErrors] = useState<Record<string, string | null>>({});
  const [saving, setSaving] = useState(false);

  const [passwords, setPasswords] = useState({ current: '', next: '', confirm: '' });
  const [timezone, setTimezone] = useState('Africa/Porto-Novo');
  const [notif, setNotif] = useState({ lowBalance: true, monthly: false, product: false });

  const [deleteOpen, setDeleteOpen] = useState(false);
  const [deleteConfirm, setDeleteConfirm] = useState('');
  const [deleting, setDeleting] = useState(false);

  useEffect(() => {
    if (user) {
      setName(user.name);
      setEmail(user.email);
    }
  }, [user]);

  const run = async (action: () => Promise<unknown>, success: string, failure: string) => {
    setSaving(true);
    try {
      await action();
      push({ title: success, variant: 'success' });
    } catch (e) {
      reportActionError(push, e, failure);
    } finally {
      setSaving(false);
    }
  };

  const saveProfile = (event: FormEvent) => {
    event.preventDefault();
    const nameError = validateName(name);
    setErrors({ name: nameError });
    if (nameError) return;
    void run(() => updateProfile({ name: name.trim(), email }), 'Profil mis à jour', 'Mise à jour du profil');
  };

  const saveEmail = (event: FormEvent) => {
    event.preventDefault();
    const emailError = validateEmail(email);
    setErrors({ email: emailError });
    if (emailError) return;
    void run(() => updateProfile({ name, email: email.trim() }), 'E-mail mis à jour', "Mise à jour de l'e-mail");
  };

  const savePassword = (event: FormEvent) => {
    event.preventDefault();
    const next = {
      current: passwords.current ? null : 'Saisissez votre mot de passe actuel.',
      next: validatePassword(passwords.next),
      confirm: validateConfirm(passwords.next, passwords.confirm),
    };
    setErrors(next);
    if (next.current || next.next || next.confirm) return;
    void run(
      () => changePassword({ currentPassword: passwords.current, newPassword: passwords.next }),
      'Mot de passe modifié',
      'Changement de mot de passe',
    );
  };

  const savePreferences = (event: FormEvent) => {
    event.preventDefault();
    void run(() => updatePreferences({ language: 'fr', timezone }), 'Préférences enregistrées', 'Enregistrement des préférences');
  };

  const saveNotifications = (event: FormEvent) => {
    event.preventDefault();
    void run(() => updatePreferences({ ...notif }), 'Notifications enregistrées', 'Enregistrement des notifications');
  };

  const onDelete = async () => {
    setDeleting(true);
    try {
      await deleteAccount();
      window.location.assign('/');
    } catch (e) {
      reportActionError(push, e, 'Suppression du compte');
    } finally {
      setDeleting(false);
    }
  };

  return (
    <div>
      <PageHeader title="Settings" description="Gérez votre profil, vos préférences et la sécurité de votre compte." source={source} />

      {loading && <Skeleton className="h-72" />}
      {error && <ErrorState message={error} onRetry={reload} />}

      {!loading && !error && (
        <div className="space-y-6">
          <Segmented value={tab} onChange={(t) => { setTab(t); setErrors({}); }} options={tabs} label="Sections des paramètres" />

          {tab === 'profile' && (
            <Card>
              <CardHeader title="Profil et informations personnelles" />
              <CardBody>
                <form onSubmit={saveProfile} noValidate className="max-w-lg space-y-4">
                  <Field label="Nom" htmlFor="set-name" error={errors.name}>
                    <Input id="set-name" value={name} onChange={(e) => setName(e.target.value)} invalid={Boolean(errors.name)} />
                  </Field>
                  <Field label="Entreprise (optionnel)" htmlFor="set-company">
                    <Input id="set-company" value={company} onChange={(e) => setCompany(e.target.value)} />
                  </Field>
                  <Button type="submit" loading={saving}>Enregistrer</Button>
                </form>
              </CardBody>
            </Card>
          )}

          {tab === 'email' && (
            <Card>
              <CardHeader title="Adresse e-mail" />
              <CardBody>
                <form onSubmit={saveEmail} noValidate className="max-w-lg space-y-4">
                  <Field label="Adresse e-mail" htmlFor="set-email" error={errors.email}>
                    <Input id="set-email" type="email" value={email} onChange={(e) => setEmail(e.target.value)} invalid={Boolean(errors.email)} />
                  </Field>
                  <Button type="submit" loading={saving}>Mettre à jour</Button>
                </form>
              </CardBody>
            </Card>
          )}

          {tab === 'password' && (
            <Card>
              <CardHeader title="Mot de passe" />
              <CardBody>
                <form onSubmit={savePassword} noValidate className="max-w-lg space-y-4">
                  <Field label="Mot de passe actuel" htmlFor="set-pw-current" error={errors.current}>
                    <PasswordInput id="set-pw-current" autoComplete="current-password" value={passwords.current} onChange={(e) => setPasswords({ ...passwords, current: e.target.value })} invalid={Boolean(errors.current)} />
                  </Field>
                  <Field label="Nouveau mot de passe" htmlFor="set-pw-next" error={errors.next} hint="8 caractères minimum, avec une lettre et un chiffre.">
                    <PasswordInput id="set-pw-next" autoComplete="new-password" value={passwords.next} onChange={(e) => setPasswords({ ...passwords, next: e.target.value })} invalid={Boolean(errors.next)} />
                  </Field>
                  <Field label="Confirmation" htmlFor="set-pw-confirm" error={errors.confirm}>
                    <PasswordInput id="set-pw-confirm" autoComplete="new-password" value={passwords.confirm} onChange={(e) => setPasswords({ ...passwords, confirm: e.target.value })} invalid={Boolean(errors.confirm)} />
                  </Field>
                  <Button type="submit" loading={saving}>Modifier le mot de passe</Button>
                </form>
              </CardBody>
            </Card>
          )}

          {tab === 'preferences' && (
            <Card>
              <CardHeader title="Préférences" />
              <CardBody>
                <form onSubmit={savePreferences} className="max-w-lg space-y-4">
                  <Field label="Langue de l'interface" htmlFor="set-lang">
                    <Select id="set-lang" value="fr" disabled>
                      <option value="fr">Français</option>
                    </Select>
                  </Field>
                  <Field label="Fuseau horaire" htmlFor="set-tz">
                    <Select id="set-tz" value={timezone} onChange={(e) => setTimezone(e.target.value)}>
                      <option value="Africa/Porto-Novo">Africa/Porto-Novo (UTC+1)</option>
                      <option value="UTC">UTC</option>
                      <option value="Europe/Paris">Europe/Paris</option>
                    </Select>
                  </Field>
                  <Button type="submit" loading={saving}>Enregistrer</Button>
                </form>
              </CardBody>
            </Card>
          )}

          {tab === 'notifications' && (
            <Card>
              <CardHeader title="Notifications" />
              <CardBody>
                <form onSubmit={saveNotifications} className="max-w-lg space-y-5">
                  <Switch id="n-low" label="Alerte de solde faible" checked={notif.lowBalance} onChange={(v) => setNotif({ ...notif, lowBalance: v })} />
                  <Switch id="n-month" label="Rapport mensuel de consommation" checked={notif.monthly} onChange={(v) => setNotif({ ...notif, monthly: v })} />
                  <Switch id="n-product" label="Nouveautés produit" checked={notif.product} onChange={(v) => setNotif({ ...notif, product: v })} />
                  <Button type="submit" loading={saving}>Enregistrer</Button>
                </form>
              </CardBody>
            </Card>
          )}

          {tab === 'security' && (
            <Card>
              <CardHeader title="Sécurité" />
              <CardBody className="max-w-xl space-y-4">
                <Notice tone="info" title="Géré par le backend">
                  La gestion des sessions actives, de l'authentification à deux facteurs et de l'historique de
                  connexion sera disponible lorsque le backend d'authentification sera connecté. Pour votre
                  sécurité, révoquez toute API Key que vous ne reconnaissez pas.
                </Notice>
              </CardBody>
            </Card>
          )}

          {tab === 'danger' && (
            <Card className="border-red-500/30">
              <CardHeader title="Suppression du compte" description="Action définitive : votre compte, vos clés et votre historique seront supprimés." />
              <CardBody>
                <Button variant="danger" onClick={() => setDeleteOpen(true)}>Supprimer mon compte</Button>
              </CardBody>
            </Card>
          )}
        </div>
      )}

      <Modal
        open={deleteOpen}
        onClose={() => { setDeleteOpen(false); setDeleteConfirm(''); }}
        title="Supprimer définitivement le compte ?"
        description='Tapez "SUPPRIMER" pour confirmer. Cette action est irréversible.'
        footer={
          <>
            <Button variant="secondary" onClick={() => { setDeleteOpen(false); setDeleteConfirm(''); }}>Annuler</Button>
            <Button variant="danger" disabled={deleteConfirm !== 'SUPPRIMER'} loading={deleting} onClick={onDelete}>
              Supprimer le compte
            </Button>
          </>
        }
      >
        <Field label="Confirmation" htmlFor="delete-confirm">
          <Input id="delete-confirm" value={deleteConfirm} onChange={(e) => setDeleteConfirm(e.target.value)} autoComplete="off" />
        </Field>
      </Modal>
    </div>
  );
}
