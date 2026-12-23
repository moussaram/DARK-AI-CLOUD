export const siteConfig = {
  name: 'DARK AI CLOUD',
  shortName: 'Dark AI Cloud',
  description:
    "Une infrastructure de modèles d'intelligence artificielle conçue pour les développeurs : texte, code, image et vidéo via une API unique.",
  mainNav: [
    { label: 'Accueil', href: '/' },
    { label: 'Modèles IA', href: '/catalog' },
    { label: 'Tarification', href: '/pricing' },
    { label: 'Documentation', href: '/docs' },
    { label: 'À propos', href: '/about' },
  ],
  footerGroups: [
    {
      title: 'Produit',
      links: [
        { label: 'Modèles IA', href: '/catalog' },
        { label: 'Tarification', href: '/pricing' },
        { label: 'Documentation', href: '/docs' },
        { label: 'Espace démo', href: '/dashboard' },
      ],
    },
    {
      title: 'Entreprise',
      links: [
        { label: 'À propos', href: '/about' },
        { label: 'Contact', href: '/contact' },
      ],
    },
    {
      title: 'Légal',
      links: [
        { label: 'Politique de confidentialité', href: '/privacy' },
        { label: "Conditions d'utilisation", href: '/terms' },
      ],
    },
  ],
} as const;

export const categoryMeta = {
  text: {
    label: 'Text AI',
    short: 'Texte',
    description:
      'Modèles intelligents pour la génération de texte, les conversations et les assistants IA.',
  },
  code: {
    label: 'Code AI',
    short: 'Code',
    description:
      'Modèles spécialisés dans la programmation, la génération de code et le débogage.',
  },
  image: {
    label: 'Image AI',
    short: 'Image',
    description:
      'Génération de visuels, illustrations et créations graphiques à partir de prompts.',
  },
  video: {
    label: 'Video AI',
    short: 'Vidéo',
    description:
      "Génération de vidéos à partir de descriptions textuelles et d'images.",
  },
} as const;

export const modelStatusMeta = {
  available: { label: 'Disponible', tone: 'green' },
  not_connected: { label: 'Backend non connecté', tone: 'amber' },
  planned: { label: 'Prévu', tone: 'violet' },
  maintenance: { label: 'Maintenance', tone: 'red' },
} as const;
