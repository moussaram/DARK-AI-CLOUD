'use client';

import { useState } from 'react';
import { Check, Copy } from 'lucide-react';
import { useCopy } from '@/hooks/use-copy';
import { cn } from '@/lib/utils';

export interface Snippet {
  label: string;
  code: string;
}

export function CodeBlock({ snippets, className }: { snippets: Snippet[]; className?: string }) {
  const [index, setIndex] = useState(0);
  const { copied, copy } = useCopy();
  const current = snippets[Math.min(index, snippets.length - 1)];

  return (
    <div className={cn('overflow-hidden rounded-xl border border-ink-600 bg-ink-900', className)}>
      <div className="flex items-center justify-between gap-2 border-b border-ink-600 bg-ink-800/80 px-2 py-1.5">
        <div className="flex gap-1 overflow-x-auto">
          {snippets.map((snippet, i) => (
            <button
              key={snippet.label}
              type="button"
              onClick={() => setIndex(i)}
              aria-pressed={i === index}
              className={cn(
                'shrink-0 rounded-md px-2.5 py-1 text-xs font-medium transition',
                i === index ? 'bg-ink-600 text-white' : 'text-slate-400 hover:text-white',
              )}
            >
              {snippet.label}
            </button>
          ))}
        </div>
        <button
          type="button"
          onClick={() => copy(current.code)}
          className="flex shrink-0 items-center gap-1.5 rounded-md px-2.5 py-1 text-xs text-slate-300 hover:bg-ink-700 hover:text-white"
        >
          {copied ? <Check className="h-3.5 w-3.5 text-emerald-400" /> : <Copy className="h-3.5 w-3.5" />}
          {copied ? 'Copié' : 'Copier'}
        </button>
      </div>
      <pre className="overflow-x-auto p-4 font-mono text-[13px] leading-relaxed text-slate-200">
        <code>{current.code}</code>
      </pre>
    </div>
  );
}
