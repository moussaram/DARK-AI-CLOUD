// Générateur pseudo-aléatoire déterministe : les données de démonstration restent
// identiques entre le serveur et le navigateur (pas d'erreur d'hydratation).
export function seeded(seed: number): () => number {
  let s = seed;
  return () => {
    s = (s * 1664525 + 1013904223) % 4294967296;
    return s / 4294967296;
  };
}

export const DEMO_LABEL = 'Données de démonstration';
