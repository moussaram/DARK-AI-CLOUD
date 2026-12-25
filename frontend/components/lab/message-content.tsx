'use client';

import { Fragment, useMemo } from 'react';
import { Check, Copy } from 'lucide-react';
import { useCopy } from '@/hooks/use-copy';

const KEYWORDS = new Set(
  ('def class return if elif else for while in not and or import from as with try except finally raise lambda yield pass break continue ' +
    'async await function const let var new this typeof instanceof export default interface type enum extends implements public private ' +
    'protected static void int float double bool boolean char string struct fn mut impl use pub match loop self None True False null ' +
    'true false undefined package func go defer select switch case throw throws catch').split(' '),
);

// Coloration légère par jeton (commentaires, chaînes, nombres, mots-clés) : pas de bibliothèque externe, donc approximative.
const TOKEN = /(#[^\n]*|\/\/[^\n]*)|("(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'|`(?:\\.|[^`\\])*`)|(\b\d+(?:\.\d+)?\b)|(\b[A-Za-z_]\w*\b)/g;

function highlight(code: string) {
  const out: { text: string; cls?: string }[] = [];
  let last = 0;
  for (const m of code.matchAll(TOKEN)) {
    const index = m.index ?? 0;
    if (index > last) out.push({ text: code.slice(last, index) });
    const [text, comment, str, num, word] = m;
    if (comment) out.push({ text, cls: 'text-slate-500 italic' });
    else if (str) out.push({ text, cls: 'text-emerald-300' });
    else if (num) out.push({ text, cls: 'text-amber-300' });
    else if (word && KEYWORDS.has(word)) out.push({ text, cls: 'text-violet-300' });
    else out.push({ text });
    last = index + text.length;
  }
  if (last < code.length) out.push({ text: code.slice(last) });
  return out;
}

function Code({ lang, code }: { lang: string; code: string }) {
  const { copied, copy } = useCopy();
  const tokens = useMemo(() => highlight(code), [code]);
  return (
    <div className="my-3 overflow-hidden rounded-lg border border-ink-600 bg-ink-900">
      <div className="flex items-center justify-between border-b border-ink-600 bg-ink-800/80 px-3 py-1.5 text-xs text-slate-400">
        <span>{lang || 'code'}</span>
        <button type="button" onClick={() => copy(code)} className="flex items-center gap-1.5 rounded px-2 py-0.5 hover:bg-ink-700 hover:text-white">
          {copied ? <Check className="h-3.5 w-3.5 text-emerald-400" aria-hidden /> : <Copy className="h-3.5 w-3.5" aria-hidden />}
          {copied ? 'Copié' : 'Copier le code'}
        </button>
      </div>
      <pre className="overflow-x-auto p-3 font-mono text-[13px] leading-relaxed text-slate-200">
        <code>
          {tokens.map((t, i) => (
            <span key={i} className={t.cls}>{t.text}</span>
          ))}
        </code>
      </pre>
    </div>
  );
}

// Les blocs ```langage … ``` sont affichés en code (copiable) ; le reste reste du texte brut (jamais interprété en HTML).
export function MessageContent({ content }: { content: string }) {
  const parts: { kind: 'text' | 'code'; lang: string; body: string }[] = [];
  const fence = /```([\w+#-]*)\n([\s\S]*?)(?:```|$)/g;
  let last = 0;
  for (const m of content.matchAll(fence)) {
    const index = m.index ?? 0;
    if (index > last) parts.push({ kind: 'text', lang: '', body: content.slice(last, index) });
    parts.push({ kind: 'code', lang: m[1] ?? '', body: (m[2] ?? '').replace(/\n$/, '') });
    last = index + m[0].length;
  }
  if (last < content.length) parts.push({ kind: 'text', lang: '', body: content.slice(last) });
  return (
    <div className="text-sm leading-relaxed text-slate-100">
      {parts.map((p, i) => (
        <Fragment key={i}>
          {p.kind === 'code' ? <Code lang={p.lang} code={p.body} /> : <p className="whitespace-pre-wrap break-words">{p.body}</p>}
        </Fragment>
      ))}
    </div>
  );
}
