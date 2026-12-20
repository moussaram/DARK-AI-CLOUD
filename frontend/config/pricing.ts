import { Coins, Gauge, LineChart, SlidersHorizontal, type LucideIcon } from 'lucide-react';
import type { ModelPricing } from '@/types';

// Configuration TEMPORAIRE des tarifs côté frontend.
// Elle est volontairement vide : aucun prix n'est présenté tant qu'il n'a pas été configuré.
// Remplacez-la par les données du backend (GET /api/v1/admin/pricing ou /api/v1/models).
// Exemple de format :
//   'dark-text-01': { unit: 'crédits', inputPer1kTokens: 0.1, outputPer1kTokens: 0.3 },
export const modelPricing: Record<string, ModelPricing> = {};

export const billingPrinciples: { title: string; description: string; icon: LucideIcon }[] = [
  {
    title: 'Paiement par crédits',
    description:
      'Rechargez votre portefeuille en crédits, puis utilisez-les sur tous les modèles de la plateforme.',
    icon: Coins,
  },
  {
    title: 'Facturation à la consommation',
    description:
      "Vous ne payez que ce que vous utilisez : tokens, images ou générations vidéo selon le modèle.",
    icon: Gauge,
  },
  {
    title: 'Tarification selon le modèle',
    description:
      'Chaque modèle possède sa propre grille tarifaire, adaptée à son coût de calcul.',
    icon: SlidersHorizontal,
  },
  {
    title: 'Suivi transparent des dépenses',
    description:
      'Consommation détaillée par modèle, par jour et par catégorie dans votre tableau de bord.',
    icon: LineChart,
  },
];

export function formatPricingSummary(pricing: ModelPricing | undefined | null): string[] {
  if (!pricing) return [];
  const lines: string[] = [];
  if (pricing.inputPer1kTokens !== undefined)
    lines.push(`${pricing.inputPer1kTokens} ${pricing.unit} / 1k tokens en entrée`);
  if (pricing.outputPer1kTokens !== undefined)
    lines.push(`${pricing.outputPer1kTokens} ${pricing.unit} / 1k tokens en sortie`);
  if (pricing.perImage !== undefined) lines.push(`${pricing.perImage} ${pricing.unit} / image`);
  if (pricing.perVideo !== undefined) lines.push(`${pricing.perVideo} ${pricing.unit} / vidéo`);
  return lines;
}
