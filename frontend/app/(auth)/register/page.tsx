import type { Metadata } from 'next';
import { AuthForm } from '@/components/forms/auth-form';

export const metadata: Metadata = { title: 'Créer un compte' };

export default function RegisterPage() {
  return <AuthForm mode="register" />;
}
