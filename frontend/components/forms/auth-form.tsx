'use client';

import { useState, type FormEvent } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import { forgotPassword, login, register, resetPassword } from '@/services/auth';
import { BackendNotConnectedError, errorMessage } from '@/services/api';
import {
  validateConfirm,
  validateEmail,
  validateName,
  validatePassword,
} from '@/lib/validation';
import { Button } from '@/components/ui/button';
import { Field, Input } from '@/components/ui/form';
import { Notice } from '@/components/ui/states';
import { PasswordInput } from './password-input';

export type AuthMode = 'login' | 'register' | 'forgot' | 'reset';

interface Values {
  name: string;
  email: string;
  password: string;
  confirm: string;
}

type Errors = Partial<Record<keyof Values, string>>;

const copy: Record<AuthMode, { title: string; subtitle: string; submit: string }> = {
  login: { title: 'Connexion', subtitle: 'Accédez à votre espace DARK AI CLOUD.', submit: 'Se connecter' },
  register: { title: 'Créer un compte', subtitle: 'Commencez à explorer les modèles IA.', submit: 'Créer mon compte' },
  forgot: {
    title: 'Mot de passe oublié',
    subtitle: 'Indiquez votre e-mail pour recevoir un lien de réinitialisation.',
    submit: 'Envoyer le lien',
  },
  reset: { title: 'Nouveau mot de passe', subtitle: 'Choisissez un nouveau mot de passe sécurisé.', submit: 'Réinitialiser' },
};

function validate(mode: AuthMode, v: Values): Errors {
  const errors: Errors = {};
  if (mode === 'register') errors.name = validateName(v.name) ?? undefined;
  if (mode !== 'reset') errors.email = validateEmail(v.email) ?? undefined;
  if (mode === 'login') errors.password = v.password ? undefined : 'Le mot de passe est obligatoire.';
  if (mode === 'register' || mode === 'reset') {
    errors.password = validatePassword(v.password) ?? undefined;
    errors.confirm = validateConfirm(v.password, v.confirm) ?? undefined;
  }
  return Object.fromEntries(Object.entries(errors).filter(([, value]) => value)) as Errors;
}

export function AuthForm({ mode, token }: { mode: AuthMode; token?: string }) {
  const router = useRouter();
  const [values, setValues] = useState<Values>({ name: '', email: '', password: '', confirm: '' });
  const [errors, setErrors] = useState<Errors>({});
  const [loading, setLoading] = useState(false);
  const [notice, setNotice] = useState<{ tone: 'warning' | 'error' | 'success'; text: string } | null>(null);

  const set = (key: keyof Values) => (event: { target: { value: string } }) => {
    setValues((prev) => ({ ...prev, [key]: event.target.value }));
    setErrors((prev) => ({ ...prev, [key]: undefined }));
  };

  const onSubmit = async (event: FormEvent) => {
    event.preventDefault();
    setNotice(null);
    const found = validate(mode, values);
    setErrors(found);
    if (Object.keys(found).length > 0) return;

    setLoading(true);
    try {
      if (mode === 'login') {
        await login({ email: values.email.trim(), password: values.password });
        router.push('/dashboard');
      } else if (mode === 'register') {
        await register({ name: values.name.trim(), email: values.email.trim(), password: values.password });
        router.push('/dashboard');
      } else if (mode === 'forgot') {
        await forgotPassword(values.email.trim());
        setNotice({ tone: 'success', text: "Si un compte correspond à cette adresse, un e-mail vient d'être envoyé." });
      } else {
        await resetPassword(token ?? '', values.password);
        router.push('/login');
      }
    } catch (e) {
      if (e instanceof BackendNotConnectedError) {
        setNotice({
          tone: 'warning',
          text: "Le service d'authentification n'est pas encore connecté. Le formulaire est prêt, mais rien n'a été envoyé ni enregistré.",
        });
      } else {
        setNotice({ tone: 'error', text: errorMessage(e) });
      }
    } finally {
      setLoading(false);
    }
  };

  const { title, subtitle, submit } = copy[mode];

  if (mode === 'reset' && !token) {
    return (
      <div>
        <h1 className="text-2xl font-semibold text-white">{title}</h1>
        <div className="mt-6 space-y-4">
          <Notice tone="error" title="Lien invalide">
            Le lien de réinitialisation est incomplet ou a expiré. Demandez un nouveau lien.
          </Notice>
          <Link href="/forgot-password" className="text-sm font-medium text-blue-300 hover:underline">
            Demander un nouveau lien
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div>
      <h1 className="text-2xl font-semibold text-white">{title}</h1>
      <p className="mt-1.5 text-sm text-slate-400">{subtitle}</p>

      <form onSubmit={onSubmit} noValidate className="mt-6 space-y-4">
        {mode === 'register' && (
          <Field label="Nom" htmlFor="name" error={errors.name}>
            <Input id="name" autoComplete="name" value={values.name} onChange={set('name')} invalid={Boolean(errors.name)} />
          </Field>
        )}
        {mode !== 'reset' && (
          <Field label="Adresse e-mail" htmlFor="email" error={errors.email}>
            <Input
              id="email"
              type="email"
              autoComplete="email"
              value={values.email}
              onChange={set('email')}
              invalid={Boolean(errors.email)}
            />
          </Field>
        )}
        {mode !== 'forgot' && (
          <Field
            label={mode === 'reset' ? 'Nouveau mot de passe' : 'Mot de passe'}
            htmlFor="password"
            error={errors.password}
            hint={mode === 'login' ? undefined : '8 caractères minimum, avec au moins une lettre et un chiffre.'}
          >
            <PasswordInput
              id="password"
              autoComplete={mode === 'login' ? 'current-password' : 'new-password'}
              value={values.password}
              onChange={set('password')}
              invalid={Boolean(errors.password)}
            />
          </Field>
        )}
        {(mode === 'register' || mode === 'reset') && (
          <Field label="Confirmation du mot de passe" htmlFor="confirm" error={errors.confirm}>
            <PasswordInput
              id="confirm"
              autoComplete="new-password"
              value={values.confirm}
              onChange={set('confirm')}
              invalid={Boolean(errors.confirm)}
            />
          </Field>
        )}

        {mode === 'login' && (
          <div className="text-right">
            <Link href="/forgot-password" className="text-sm text-blue-300 hover:underline">
              Mot de passe oublié ?
            </Link>
          </div>
        )}

        {notice && <Notice tone={notice.tone}>{notice.text}</Notice>}

        <Button type="submit" size="lg" loading={loading} className="w-full">
          {submit}
        </Button>
      </form>

      <div className="mt-6 space-y-2 text-center text-sm text-slate-400">
        {mode === 'login' && (
          <p>
            Pas encore de compte ?{' '}
            <Link href="/register" className="font-medium text-blue-300 hover:underline">
              Créer un compte
            </Link>
          </p>
        )}
        {mode === 'register' && (
          <>
            <p className="text-xs text-slate-500">
              En créant un compte, vous acceptez les{' '}
              <Link href="/terms" className="underline hover:text-white">
                conditions d'utilisation
              </Link>{' '}
              et la{' '}
              <Link href="/privacy" className="underline hover:text-white">
                politique de confidentialité
              </Link>
              .
            </p>
            <p>
              Déjà inscrit ?{' '}
              <Link href="/login" className="font-medium text-blue-300 hover:underline">
                Se connecter
              </Link>
            </p>
          </>
        )}
        {(mode === 'forgot' || mode === 'reset') && (
          <p>
            <Link href="/login" className="font-medium text-blue-300 hover:underline">
              Retour à la connexion
            </Link>
          </p>
        )}
        <p>
          <Link href="/dashboard" className="text-xs text-slate-500 underline hover:text-white">
            Découvrir l'espace démo
          </Link>
        </p>
      </div>
    </div>
  );
}
