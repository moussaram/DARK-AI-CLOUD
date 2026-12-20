import { BackendNotConnectedError, errorMessage } from '@/services/api';

type Push = (toast: {
  title: string;
  description?: string;
  variant?: 'success' | 'error' | 'info' | 'warning';
}) => void;

// Affiche une erreur d'action : "backend non connecté" est présenté comme un avertissement clair,
// jamais comme un succès.
export function reportActionError(push: Push, error: unknown, title = 'Action impossible') {
  if (error instanceof BackendNotConnectedError) {
    push({
      title: 'Backend non connecté',
      description: `${title} : aucune modification n'a été effectuée.`,
      variant: 'warning',
    });
    return;
  }
  push({ title, description: errorMessage(error), variant: 'error' });
}
