import type { Snippet } from '@/components/ui/code-block';
import { PUBLIC_API_URL, chatSnippets, imageSnippets, videoSnippets } from '@/lib/code-examples';

export type DocBlock =
  | { type: 'h3'; text: string }
  | { type: 'p'; text: string }
  | { type: 'list'; items: string[] }
  | { type: 'code'; snippets: Snippet[] }
  | { type: 'table'; head: string[]; rows: string[][] }
  | { type: 'note'; text: string };

export interface DocSection {
  slug: string;
  title: string;
  summary: string;
  blocks: DocBlock[];
}

const json = (label: string, code: string): Snippet[] => [{ label, code }];

export const docSections: DocSection[] = [
  {
    slug: 'introduction',
    title: 'Introduction',
    summary: "Présentation de l'API DARK AI CLOUD et de ses quatre familles de modèles.",
    blocks: [
      {
        type: 'p',
        text: "DARK AI CLOUD donne accès à des modèles d'intelligence artificielle de texte, de code, d'image et de vidéo à travers une API unique, authentifiée par clé et facturée à la consommation.",
      },
      {
        type: 'table',
        head: ['Catégorie', 'Usage', 'Endpoint'],
        rows: [
          ['Text AI', 'Conversations, rédaction, assistants', 'POST /v1/chat/completions'],
          ['Code AI', 'Génération de code, débogage', 'POST /v1/chat/completions'],
          ['Image AI', 'Images à partir de prompts', 'POST /v1/images/generations'],
          ['Video AI', 'Vidéos à partir de texte et d\'images', 'POST /v1/videos/generations'],
        ],
      },
      { type: 'h3', text: 'URL de base' },
      { type: 'code', snippets: json('URL', PUBLIC_API_URL) },
      {
        type: 'note',
        text: "Les routes de cette documentation sont des contrats prévisionnels. Elles seront validées et ajustées lors du développement du backend.",
      },
    ],
  },
  {
    slug: 'quick-start',
    title: 'Quick Start',
    summary: 'Envoyer votre première requête en quelques minutes.',
    blocks: [
      {
        type: 'list',
        items: [
          'Créez un compte depuis la page d\'inscription.',
          'Choisissez un modèle dans le catalogue (par exemple dark-text-01).',
          'Générez une API Key depuis la page API Keys du tableau de bord.',
          'Envoyez une requête avec votre clé dans l\'en-tête Authorization.',
        ],
      },
      { type: 'h3', text: 'Première requête' },
      { type: 'code', snippets: chatSnippets() },
      { type: 'h3', text: 'Réponse attendue (format prévisionnel)' },
      {
        type: 'code',
        snippets: json(
          'JSON',
          `{
  "id": "chatcmpl_123",
  "model": "dark-text-01",
  "choices": [
    {
      "index": 0,
      "message": { "role": "assistant", "content": "L'intelligence artificielle est..." },
      "finish_reason": "stop"
    }
  ],
  "usage": { "prompt_tokens": 14, "completion_tokens": 96, "total_tokens": 110 }
}`,
        ),
      },
    ],
  },
  {
    slug: 'authentication',
    title: 'Authentication',
    summary: "Authentifier vos requêtes avec une API Key.",
    blocks: [
      {
        type: 'p',
        text: "Chaque requête d'inférence doit inclure votre clé dans l'en-tête HTTP Authorization, au format Bearer.",
      },
      { type: 'code', snippets: json('HTTP', 'Authorization: Bearer YOUR_API_KEY') },
      {
        type: 'list',
        items: [
          'Utilisez toujours HTTPS.',
          "N'exposez jamais une clé dans du code exécuté côté navigateur ou dans un dépôt public.",
          'Utilisez une clé par projet pour pouvoir la révoquer sans impacter les autres.',
        ],
      },
      {
        type: 'note',
        text: "Une clé absente ou invalide renvoie une erreur 401. Voir la section Errors.",
      },
    ],
  },
  {
    slug: 'api-keys',
    title: 'API Keys',
    summary: 'Créer, consulter et révoquer vos clés.',
    blocks: [
      {
        type: 'p',
        text: "Les clés se gèrent depuis la page API Keys du tableau de bord. Le secret complet n'est affiché qu'une seule fois, à la création : copiez-le immédiatement et conservez-le dans un gestionnaire de secrets.",
      },
      {
        type: 'table',
        head: ['Méthode', 'Route', 'Description'],
        rows: [
          ['POST', '/api/v1/keys', 'Créer une clé (nom)'],
          ['GET', '/api/v1/keys', 'Lister les clés (secret masqué)'],
          ['DELETE', '/api/v1/keys/{key_id}', 'Révoquer une clé'],
        ],
      },
      {
        type: 'code',
        snippets: json(
          'cURL',
          `curl -X POST ${PUBLIC_API_URL}/api/v1/keys \\
  -H "Content-Type: application/json" \\
  -d '{"name": "Application web"}'`,
        ),
      },
      {
        type: 'note',
        text: "Une clé révoquée cesse immédiatement de fonctionner. Cette action est irréversible.",
      },
    ],
  },
  {
    slug: 'models',
    title: 'Models',
    summary: 'Lister les modèles et consulter leurs informations.',
    blocks: [
      {
        type: 'table',
        head: ['Méthode', 'Route', 'Description'],
        rows: [
          ['GET', '/api/v1/models', 'Liste des modèles du catalogue'],
          ['GET', '/api/v1/models/{model_id}', 'Détail d\'un modèle'],
        ],
      },
      { type: 'code', snippets: json('cURL', `curl ${PUBLIC_API_URL}/api/v1/models`) },
      {
        type: 'p',
        text: "Chaque modèle expose notamment un identifiant (utilisé dans le champ model des requêtes), une catégorie, des capacités et un statut de disponibilité. Seuls les modèles au statut available peuvent être appelés.",
      },
    ],
  },
  {
    slug: 'text-generation',
    title: 'Text Generation',
    summary: 'Conversations et génération de texte.',
    blocks: [
      { type: 'p', text: 'POST /v1/chat/completions' },
      {
        type: 'table',
        head: ['Paramètre', 'Type', 'Description'],
        rows: [
          ['model', 'string', 'Identifiant du modèle (ex. dark-text-01)'],
          ['messages', 'array', 'Liste de messages { role, content }'],
          ['temperature', 'number', 'Créativité de la réponse (0 à 2)'],
          ['max_tokens', 'integer', 'Longueur maximale de la réponse'],
        ],
      },
      { type: 'code', snippets: chatSnippets() },
    ],
  },
  {
    slug: 'code-generation',
    title: 'Code Generation',
    summary: 'Génération, explication et débogage de code.',
    blocks: [
      {
        type: 'p',
        text: "Les modèles Code AI utilisent le même endpoint que les modèles texte. Seul l'identifiant du modèle change.",
      },
      {
        type: 'code',
        snippets: chatSnippets('dark-code-01', 'Write a Python function that validates an email address.'),
      },
    ],
  },
  {
    slug: 'image-generation',
    title: 'Image Generation',
    summary: "Générer des images à partir d'un prompt.",
    blocks: [
      { type: 'p', text: 'POST /v1/images/generations' },
      {
        type: 'table',
        head: ['Paramètre', 'Type', 'Description'],
        rows: [
          ['model', 'string', 'Identifiant du modèle (ex. dark-image-01)'],
          ['prompt', 'string', "Description de l'image souhaitée"],
          ['size', 'string', 'Résolution, par exemple 1024x1024'],
          ['n', 'integer', "Nombre d'images à générer"],
        ],
      },
      { type: 'code', snippets: imageSnippets() },
    ],
  },
  {
    slug: 'video-generation',
    title: 'Video Generation',
    summary: 'Générer une vidéo et suivre la tâche.',
    blocks: [
      {
        type: 'p',
        text: "La génération vidéo est asynchrone : la création renvoie un identifiant de tâche (job_id) que vous interrogez jusqu'à obtenir le statut completed ou failed.",
      },
      {
        type: 'table',
        head: ['Méthode', 'Route', 'Description'],
        rows: [
          ['POST', '/v1/videos/generations', 'Créer une tâche de génération'],
          ['GET', '/v1/videos/{job_id}', "Consulter le statut d'une tâche"],
        ],
      },
      { type: 'code', snippets: videoSnippets() },
    ],
  },
  {
    slug: 'usage-billing',
    title: 'Usage & Billing',
    summary: 'Consulter votre consommation, votre solde et vos transactions.',
    blocks: [
      {
        type: 'table',
        head: ['Méthode', 'Route', 'Description'],
        rows: [
          ['GET', '/api/v1/usage', 'Consommation (par jour, modèle, catégorie)'],
          ['GET', '/api/v1/wallet', 'Solde du portefeuille'],
          ['GET', '/api/v1/transactions', 'Historique des opérations'],
        ],
      },
      {
        type: 'p',
        text: "La facturation repose sur des crédits prépayés débités selon la consommation : tokens pour le texte et le code, nombre d'images, nombre de générations vidéo. Les tarifs par modèle sont publiés sur la page Tarification.",
      },
    ],
  },
  {
    slug: 'errors',
    title: 'Errors',
    summary: "Codes d'erreur et format des réponses.",
    blocks: [
      {
        type: 'table',
        head: ['Code', 'Signification'],
        rows: [
          ['400', 'Requête invalide (paramètre manquant ou incorrect)'],
          ['401', 'Clé API absente ou invalide'],
          ['402', 'Crédits insuffisants'],
          ['403', "Accès refusé à cette ressource"],
          ['404', 'Ressource ou modèle introuvable'],
          ['429', 'Limite de requêtes atteinte'],
          ['500', 'Erreur interne du serveur'],
          ['503', 'Modèle indisponible ou en cours de chargement'],
        ],
      },
      {
        type: 'code',
        snippets: json(
          'JSON',
          `{
  "error": {
    "code": "insufficient_credits",
    "message": "Votre solde est insuffisant pour cette requête."
  }
}`,
        ),
      },
    ],
  },
  {
    slug: 'rate-limits',
    title: 'Rate Limits',
    summary: "Limites d'utilisation.",
    blocks: [
      {
        type: 'p',
        text: "Des limites de requêtes seront appliquées par clé et par modèle afin de garantir la qualité de service. Leurs valeurs seront définies par l'administration de la plateforme et publiées ici.",
      },
      {
        type: 'note',
        text: "Lorsqu'une limite est atteinte, l'API répond avec le code 429. Patientez avant de réessayer, idéalement avec un délai croissant entre les tentatives.",
      },
    ],
  },
];

export function getDocSection(slug: string): DocSection | undefined {
  return docSections.find((section) => section.slug === slug);
}
