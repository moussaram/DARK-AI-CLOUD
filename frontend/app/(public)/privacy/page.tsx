import type { Metadata } from 'next';
import { LegalPage } from '@/components/marketing/legal-page';

export const metadata: Metadata = { title: 'Politique de confidentialité' };

export default function PrivacyPage() {
  return (
    <LegalPage
      title="Politique de confidentialité"
      intro="Cette politique décrit les données personnelles que DARK AI CLOUD prévoit de collecter, pourquoi, et comment vous pouvez exercer vos droits."
      sections={[
        {
          title: 'Données collectées',
          paragraphs: [
            "Données de compte : nom, adresse e-mail et mot de passe (stocké sous forme hachée par le backend).",
            "Données d'usage : requêtes envoyées à l'API, modèles utilisés, consommation de crédits et historique des transactions.",
          ],
        },
        {
          title: 'Finalités',
          paragraphs: [
            "Fournir le service, authentifier les utilisateurs, calculer la facturation, assurer la sécurité et prévenir les abus.",
          ],
        },
        {
          title: 'Contenus envoyés aux modèles',
          paragraphs: [
            "Les modalités de conservation des prompts et des contenus générés seront précisées avant l'ouverture publique de la plateforme.",
          ],
        },
        {
          title: 'Vos droits',
          paragraphs: [
            "Vous pourrez accéder à vos données, les rectifier, les exporter et demander la suppression de votre compte depuis les paramètres ou via la page de contact.",
          ],
        },
        {
          title: 'Contact',
          paragraphs: ['Pour toute question relative à vos données, utilisez la page Contact.'],
        },
      ]}
    />
  );
}
