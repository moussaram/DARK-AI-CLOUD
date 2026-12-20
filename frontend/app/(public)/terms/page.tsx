import type { Metadata } from 'next';
import { LegalPage } from '@/components/marketing/legal-page';

export const metadata: Metadata = { title: "Conditions d'utilisation" };

export default function TermsPage() {
  return (
    <LegalPage
      title="Conditions d'utilisation"
      intro="Ces conditions encadrent l'utilisation de la plateforme DARK AI CLOUD et de son API."
      sections={[
        {
          title: 'Objet',
          paragraphs: [
            "DARK AI CLOUD fournit l'accès à des modèles d'intelligence artificielle via une API authentifiée par clé et facturée à la consommation.",
          ],
        },
        {
          title: 'Compte et API Keys',
          paragraphs: [
            "Vous êtes responsable de la confidentialité de vos clés API et de toute activité réalisée avec elles. Une clé compromise doit être révoquée sans délai.",
          ],
        },
        {
          title: 'Crédits et facturation',
          paragraphs: [
            "Les services sont facturés en crédits selon la consommation et la grille tarifaire du modèle utilisé. Les modalités de paiement et de remboursement seront précisées avant l'ouverture publique.",
          ],
        },
        {
          title: 'Usages interdits',
          paragraphs: [
            "Il est interdit d'utiliser la plateforme pour des activités illégales, pour contourner les limites d'utilisation ou pour porter atteinte à la sécurité du service.",
          ],
        },
        {
          title: 'Disponibilité',
          paragraphs: [
            "Les modèles peuvent être indisponibles, en maintenance ou modifiés. Aucune disponibilité continue n'est garantie tant qu'un engagement de niveau de service n'a pas été publié.",
          ],
        },
      ]}
    />
  );
}
