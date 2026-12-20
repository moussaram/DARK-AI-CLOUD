'use client';

import { cn } from '@/lib/utils';

export function Segmented<T extends string | number>({
  value,
  onChange,
  options,
  label,
}: {
  value: T;
  onChange: (value: T) => void;
  options: { value: T; label: string }[];
  label: string;
}) {
  return (
    <div
      role="group"
      aria-label={label}
      className="flex max-w-full gap-1 overflow-x-auto rounded-lg border border-ink-600 bg-ink-900 p-1"
    >
      {options.map((option) => {
        const active = option.value === value;
        return (
          <button
            key={String(option.value)}
            type="button"
            aria-pressed={active}
            onClick={() => onChange(option.value)}
            className={cn(
              'shrink-0 rounded-md px-3 py-1.5 text-sm font-medium transition',
              active ? 'bg-ink-600 text-white shadow' : 'text-slate-400 hover:text-white',
            )}
          >
            {option.label}
          </button>
        );
      })}
    </div>
  );
}
