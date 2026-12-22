import type { AccountStatus, DeployStatus, DownloadStatus, EngineStatus, GenerationStatus } from '@/types';
import { Badge } from '@/components/ui/badge';

export function EngineStatusBadge({ status }: { status: EngineStatus }) {
  const map = {
    online: ['green', 'Online'],
    offline: ['neutral', 'Offline'],
    loading: ['amber', 'Loading'],
    error: ['red', 'Error'],
    not_integrated: ['neutral', 'Non intégré'],
  } as const;
  const [tone, label] = map[status];
  return <Badge tone={tone}>{label}</Badge>;
}

export function AccountStatusBadge({ status }: { status: AccountStatus }) {
  return status === 'active' ? <Badge tone="green">Actif</Badge> : <Badge tone="red">Suspendu</Badge>;
}

export function DeployStatusBadge({ status }: { status: DeployStatus }) {
  const map = {
    not_deployed: ['neutral', 'Non déployé'],
    deploying: ['amber', 'Déploiement…'],
    deployed: ['green', 'Déployé'],
    stopped: ['neutral', 'Arrêté'],
    error: ['red', 'Erreur'],
  } as const;
  const [tone, label] = map[status];
  return <Badge tone={tone}>{label}</Badge>;
}

export function DownloadStatusBadge({ status }: { status: DownloadStatus }) {
  const map = {
    none: ['neutral', 'Non téléchargé'],
    downloading: ['blue', 'Téléchargement'],
    completed: ['green', 'Téléchargé'],
    failed: ['red', 'Échec'],
    cancelled: ['neutral', 'Annulé'],
  } as const;
  const [tone, label] = map[status];
  return <Badge tone={tone}>{label}</Badge>;
}

export function GenerationStatusBadge({ status }: { status: GenerationStatus }) {
  const map = {
    queued: ['neutral', 'En file'],
    running: ['blue', 'En cours'],
    completed: ['green', 'Terminée'],
    failed: ['red', 'Échouée'],
  } as const;
  const [tone, label] = map[status];
  return <Badge tone={tone}>{label}</Badge>;
}
