import {
  BenefitsSection,
  CategoriesSection,
  CtaSection,
  Hero,
  HowItWorksSection,
  PricingTeaserSection,
} from '@/components/marketing/sections';

export default function HomePage() {
  return (
    <>
      <Hero />
      <CategoriesSection />
      <BenefitsSection />
      <HowItWorksSection />
      <PricingTeaserSection />
      <CtaSection />
    </>
  );
}
