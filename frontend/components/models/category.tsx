import { Clapperboard, Code2, Image as ImageIcon, MessageSquareText, type LucideIcon } from 'lucide-react';
import { categoryMeta, modelStatusMeta } from '@/config/site';
import type { ModelCategory, ModelStatus } from '@/types';
import { Badge, type BadgeTone } from '@/components/ui/badge';
import { cn } from '@/lib/utils';

export const categoryIcons: Record<ModelCategory, LucideIcon> = {
  text: MessageSquareText,
  code: Code2,
  image: ImageIcon,
  video: Clapperboard,
};

const categoryGradients: Record<ModelCategory, string> = {
  text: 'from-blue-500/25 to-blue-500/5 text-blue-300',
  code: 'from-violet-500/25 to-violet-500/5 text-violet-300',
  image: 'from-cyan-500/25 to-cyan-500/5 text-cyan-300',
  video: 'from-fuchsia-500/25 to-fuchsia-500/5 text-fuchsia-300',
};

export function CategoryIcon({ category, className }: { category: ModelCategory; className?: string }) {
  const Icon = categoryIcons[category];
  return (
    <span
      className={cn(
        'inline-flex h-11 w-11 shrink-0 items-center justify-center rounded-xl border border-white/5 bg-gradient-to-br',
        categoryGradients[category],
        className,
      )}
    >
      <Icon className="h-5 w-5" aria-hidden />
    </span>
  );
}

export function CategoryBadge({ category }: { category: ModelCategory }) {
  const tone: Record<ModelCategory, BadgeTone> = { text: 'blue', code: 'violet', image: 'blue', video: 'violet' };
  return <Badge tone={tone[category]}>{categoryMeta[category].label}</Badge>;
}

export function StatusBadge({ status }: { status: ModelStatus }) {
  const meta = modelStatusMeta[status];
  return <Badge tone={meta.tone}>{meta.label}</Badge>;
}
