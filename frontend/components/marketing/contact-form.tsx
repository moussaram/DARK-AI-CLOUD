'use client';

import { useState, type FormEvent } from 'react';
import { sendContactMessage } from '@/services/account';
import { BackendNotConnectedError, errorMessage } from '@/services/api';
import { validateEmail, validateName } from '@/lib/validation';
import { Button } from '@/components/ui/button';
import { Field, Input, Textarea } from '@/components/ui/form';
import { Notice } from '@/components/ui/states';

export function ContactForm() {
  const [values, setValues] = useState({ name: '', email: '', message: '' });
  const [errors, setErrors] = useState<Partial<Record<keyof typeof values, string>>>({});
  const [loading, setLoading] = useState(false);
  const [notice, setNotice] = useState<{ tone: 'warning' | 'error' | 'success'; text: string } | null>(null);

  const set = (key: keyof typeof values) => (e: { target: { value: string } }) => {
    setValues((v) => ({ ...v, [key]: e.target.value }));
    setErrors((prev) => ({ ...prev, [key]: undefined }));
  };

  const onSubmit = async (event: FormEvent) => {
    event.preventDefault();
    setNotice(null);
    const next = {
      name: validateName(values.name) ?? undefined,
      email: validateEmail(values.email) ?? undefined,
      message: values.message.trim().length < 10 ? 'Le message doit contenir au moins 10 caractères.' : undefined,
    };
    setErrors(next);
    if (next.name || next.email || next.message) return;

    setLoading(true);
    try {
      await sendContactMessage({ name: values.name.trim(), email: values.email.trim(), message: values.message.trim() });
      setNotice({ tone: 'success', text: 'Votre message a bien été envoyé.' });
      setValues({ name: '', email: '', message: '' });
    } catch (e) {
      setNotice(
        e instanceof BackendNotConnectedError
          ? {
              tone: 'warning',
              text: "Le service de contact n'est pas encore connecté : votre message n'a pas été envoyé.",
            }
          : { tone: 'error', text: errorMessage(e) },
      );
    } finally {
      setLoading(false);
    }
  };

  return (
    <form onSubmit={onSubmit} noValidate className="space-y-4">
      <Field label="Nom" htmlFor="contact-name" error={errors.name}>
        <Input id="contact-name" value={values.name} onChange={set('name')} invalid={Boolean(errors.name)} />
      </Field>
      <Field label="Adresse e-mail" htmlFor="contact-email" error={errors.email}>
        <Input
          id="contact-email"
          type="email"
          value={values.email}
          onChange={set('email')}
          invalid={Boolean(errors.email)}
        />
      </Field>
      <Field label="Message" htmlFor="contact-message" error={errors.message}>
        <Textarea
          id="contact-message"
          rows={6}
          value={values.message}
          onChange={set('message')}
          invalid={Boolean(errors.message)}
        />
      </Field>
      {notice && <Notice tone={notice.tone}>{notice.text}</Notice>}
      <Button type="submit" size="lg" loading={loading} className="w-full sm:w-auto">
        Envoyer le message
      </Button>
    </form>
  );
}
