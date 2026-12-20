'use client';

import { Button } from '@/components/ui/button';
import { ErrorState } from '@/components/ui/states';

export default function GlobalError({ error, reset }: { error: Error & { digest?: string }; reset: () => void }) {
  return (
    <main className="mx-auto flex min-h-screen max-w-lg items-center px-6">
      <div className="w-full space-y-4">
        <ErrorState message={error.message || "Une erreur est survenue lors de l'affichage de la page."} onRetry={reset} />
        <div className="text-center">
          <Button variant="ghost" size="sm" onClick={() => (window.location.href = '/')}>
            Retour à l'accueil
          </Button>
        </div>
      </div>
    </main>
  );
}
