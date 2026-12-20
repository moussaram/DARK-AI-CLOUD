import type { AIModel } from '@/types';

// DÉMONSTRATION : modèles du catalogue prévisionnel. Aucun n'est déployé tant que le backend
// n'est pas connecté (statuts "not_connected" ou "planned").
export const demoModels: AIModel[] = [
  {
    id: 'dark-text-01',
    name: 'Dark Text 01',
    category: 'text',
    description:
      'Modèle généraliste destiné aux conversations, à la rédaction, à la synthèse et aux assistants IA.',
    capabilities: ['Conversation', 'Rédaction', 'Synthèse', 'Traduction'],
    status: 'not_connected',
    features: [
      'Interface compatible avec le format chat completions',
      'Instructions système et historique de conversation',
      'Paramètres de température et de longueur maximale',
    ],
    useCases: ['Assistant client', 'Génération de contenu', 'Résumé de documents'],
    tech: [
      { label: 'Endpoint', value: 'POST /v1/chat/completions' },
      { label: 'Contexte', value: 'À définir par le backend' },
      { label: 'Moteur', value: 'À définir par le backend' },
    ],
  },
  {
    id: 'dark-text-lite',
    name: 'Dark Text Lite',
    category: 'text',
    description:
      'Variante légère prévue pour les usages à fort volume et faible latence : classification, extraction, réponses courtes.',
    capabilities: ['Réponses rapides', 'Classification', 'Extraction'],
    status: 'planned',
    features: ['Latence réduite', 'Adapté aux traitements en masse'],
    useCases: ['Tri de tickets', 'Extraction de champs', 'Modération'],
    tech: [
      { label: 'Endpoint', value: 'POST /v1/chat/completions' },
      { label: 'Contexte', value: 'À définir par le backend' },
    ],
  },
  {
    id: 'dark-code-01',
    name: 'Dark Code 01',
    category: 'code',
    description:
      "Modèle spécialisé dans la génération de code, la complétion, le débogage et l'explication de programmes.",
    capabilities: ['Génération de code', 'Débogage', 'Refactorisation', 'Explication'],
    status: 'not_connected',
    features: [
      'Compatible avec le format chat completions',
      'Réponses structurées avec blocs de code',
      'Prévu pour plusieurs langages de programmation',
    ],
    useCases: ['Assistant IDE', 'Revue de code', 'Génération de tests'],
    tech: [
      { label: 'Endpoint', value: 'POST /v1/chat/completions' },
      { label: 'Contexte', value: 'À définir par le backend' },
      { label: 'Moteur', value: 'À définir par le backend' },
    ],
  },
  {
    id: 'dark-code-review',
    name: 'Dark Code Review',
    category: 'code',
    description:
      'Modèle prévu pour analyser des diffs, détecter des anomalies et proposer des corrections commentées.',
    capabilities: ['Analyse de diff', 'Détection de bugs', 'Suggestions'],
    status: 'planned',
    features: ['Entrées longues (diffs, fichiers)', 'Commentaires structurés'],
    useCases: ['Revue de pull request', 'Audit de qualité'],
    tech: [
      { label: 'Endpoint', value: 'POST /v1/chat/completions' },
      { label: 'Contexte', value: 'À définir par le backend' },
    ],
  },
  {
    id: 'dark-image-01',
    name: 'Dark Image 01',
    category: 'image',
    description:
      "Modèle de génération d'images à partir de descriptions textuelles : illustrations, visuels marketing, concepts.",
    capabilities: ['Texte vers image', 'Plusieurs résolutions', 'Génération par lot'],
    status: 'not_connected',
    features: ['Résolutions configurables', "Plusieurs images possibles par requête"],
    useCases: ['Visuels marketing', 'Illustrations', 'Maquettes conceptuelles'],
    tech: [
      { label: 'Endpoint', value: 'POST /v1/images/generations' },
      { label: 'Résolutions', value: 'À définir par le backend' },
      { label: 'Moteur', value: 'À définir par le backend' },
    ],
  },
  {
    id: 'dark-image-fast',
    name: 'Dark Image Fast',
    category: 'image',
    description:
      "Variante rapide prévue pour le prototypage : aperçus d'images en un temps de génération réduit.",
    capabilities: ['Aperçus rapides', 'Itérations successives'],
    status: 'planned',
    features: ['Temps de génération réduit', 'Idéal pour explorer des idées'],
    useCases: ['Moodboards', 'Exploration créative'],
    tech: [
      { label: 'Endpoint', value: 'POST /v1/images/generations' },
      { label: 'Résolutions', value: 'À définir par le backend' },
    ],
  },
  {
    id: 'dark-video-01',
    name: 'Dark Video 01',
    category: 'video',
    description:
      'Modèle de génération de vidéos à partir de descriptions textuelles, avec suivi asynchrone des tâches.',
    capabilities: ['Texte vers vidéo', 'Suivi de tâche', 'Durées configurables'],
    status: 'not_connected',
    features: [
      'Génération asynchrone (identifiant de tâche)',
      'Consultation du statut via GET /v1/videos/{job_id}',
    ],
    useCases: ['Clips promotionnels', 'Prototypes animés'],
    tech: [
      { label: 'Endpoint', value: 'POST /v1/videos/generations' },
      { label: 'Suivi', value: 'GET /v1/videos/{job_id}' },
      { label: 'Moteur', value: 'À définir par le backend' },
    ],
  },
  {
    id: 'dark-video-i2v',
    name: 'Dark Video I2V',
    category: 'video',
    description:
      "Modèle prévu pour animer une image de référence à partir d'un prompt (image vers vidéo).",
    capabilities: ['Image vers vidéo', 'Image de référence', 'Suivi de tâche'],
    status: 'planned',
    features: ["Image de référence en entrée", 'Génération asynchrone'],
    useCases: ['Animation de visuels', 'Présentations produit'],
    tech: [
      { label: 'Endpoint', value: 'POST /v1/videos/generations' },
      { label: 'Suivi', value: 'GET /v1/videos/{job_id}' },
    ],
  },
];
