import type { DocBlock } from '@/content/docs';
import { Notice } from '@/components/ui/states';
import { CodeBlock } from '@/components/ui/code-block';

export function DocBlocks({ blocks }: { blocks: DocBlock[] }) {
  return (
    <div className="space-y-5">
      {blocks.map((block, index) => {
        switch (block.type) {
          case 'h3':
            return (
              <h3 key={index} className="pt-3 text-lg font-semibold text-white">
                {block.text}
              </h3>
            );
          case 'p':
            return (
              <p key={index} className="leading-relaxed text-slate-300">
                {block.text}
              </p>
            );
          case 'list':
            return (
              <ul key={index} className="list-disc space-y-1.5 pl-6 text-slate-300">
                {block.items.map((item) => (
                  <li key={item}>{item}</li>
                ))}
              </ul>
            );
          case 'code':
            return <CodeBlock key={index} snippets={block.snippets} />;
          case 'note':
            return (
              <Notice key={index} tone="info">
                {block.text}
              </Notice>
            );
          case 'table':
            return (
              <div key={index} className="overflow-x-auto rounded-xl border border-ink-600">
                <table className="w-full min-w-[480px] text-left text-sm">
                  <thead className="bg-ink-800 text-xs uppercase tracking-wide text-slate-400">
                    <tr>
                      {block.head.map((h) => (
                        <th key={h} scope="col" className="px-4 py-3 font-medium">
                          {h}
                        </th>
                      ))}
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-ink-600">
                    {block.rows.map((row) => (
                      <tr key={row.join('|')}>
                        {row.map((cell, i) => (
                          <td key={i} className={i === 0 ? 'px-4 py-3 font-mono text-blue-300' : 'px-4 py-3 text-slate-300'}>
                            {cell}
                          </td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            );
        }
      })}
    </div>
  );
}
