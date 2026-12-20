import type { ModelCategory, UsageData, UsagePoint } from '@/types';
import { seeded } from './rng';

// DÉMONSTRATION : série de consommation fictive générée de façon déterministe.
const TOTAL_DAYS = 90;
const END = Date.UTC(2026, 11, 19);

function buildSeries(): UsagePoint[] {
  const r = seeded(42);
  return Array.from({ length: TOTAL_DAYS }, (_, i) => {
    const date = new Date(END - (TOTAL_DAYS - 1 - i) * 86_400_000).toISOString().slice(0, 10);
    const requests = Math.round(40 + i * 0.9 + r() * 70);
    const images = Math.round(r() * 14);
    const videos = Math.round(r() * 3);
    const tokens = requests * Math.round(700 + r() * 900);
    const cost = Math.round((requests * 0.12 + images * 0.8 + videos * 6 + r() * 5) * 100) / 100;
    return { date, cost, requests, tokens, images, videos };
  });
}

const allSeries = buildSeries();

const modelShares: { model: string; category: ModelCategory; share: number }[] = [
  { model: 'dark-text-01', category: 'text', share: 0.42 },
  { model: 'dark-code-01', category: 'code', share: 0.31 },
  { model: 'dark-image-01', category: 'image', share: 0.17 },
  { model: 'dark-video-01', category: 'video', share: 0.1 },
];

const monthly = [
  { month: 'Juil.', cost: 640 },
  { month: 'Août', cost: 812 },
  { month: 'Sept.', cost: 905 },
  { month: 'Oct.', cost: 1120 },
  { month: 'Nov.', cost: 1384 },
  { month: 'Déc.', cost: 1196 },
];

export function getDemoUsage(days: number): UsageData {
  const series = allSeries.slice(-days);
  const totalCost = series.reduce((s, p) => s + p.cost, 0);
  const totalRequests = series.reduce((s, p) => s + p.requests, 0);
  const totalTokens = series.reduce((s, p) => s + p.tokens, 0);
  const images = series.reduce((s, p) => s + p.images, 0);
  const videos = series.reduce((s, p) => s + p.videos, 0);

  return {
    series,
    summary: {
      totalCost: Math.round(totalCost * 100) / 100,
      totalRequests,
      totalTokens,
      images,
      videos,
      modelsUsed: modelShares.length,
    },
    byModel: modelShares.map((m) => ({
      model: m.model,
      category: m.category,
      requests: Math.round(totalRequests * m.share),
    })),
    byCategory: modelShares.map((m) => ({
      category: m.category,
      value: Math.round(totalCost * m.share * 100) / 100,
    })),
    monthly,
  };
}
