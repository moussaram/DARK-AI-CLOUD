'use client';

import { useMemo, useState, type ReactNode } from 'react';
import { ArrowDown, ArrowUp, ChevronLeft, ChevronRight, Search } from 'lucide-react';
import { cn } from '@/lib/utils';
import { Button } from './button';
import { EmptyState } from './states';
import { Input, Select } from './form';

export interface Column<T> {
  key: string;
  header: string;
  render: (row: T) => ReactNode;
  sortValue?: (row: T) => string | number;
  className?: string;
}

export interface TableFilter<T> {
  label: string;
  options: { value: string; label: string }[];
  match: (row: T, value: string) => boolean;
}

interface DataTableProps<T extends { id: string }> {
  rows: T[];
  columns: Column<T>[];
  searchText?: (row: T) => string;
  searchPlaceholder?: string;
  filters?: TableFilter<T>[];
  pageSize?: number;
  emptyTitle?: string;
  emptyDescription?: string;
  caption: string;
}

export function DataTable<T extends { id: string }>({
  rows,
  columns,
  searchText,
  searchPlaceholder = 'Rechercher…',
  filters = [],
  pageSize = 8,
  emptyTitle = 'Aucun résultat',
  emptyDescription = 'Aucune donnée ne correspond à vos critères.',
  caption,
}: DataTableProps<T>) {
  const [query, setQuery] = useState('');
  const [filterValues, setFilterValues] = useState<string[]>(() => filters.map(() => 'all'));
  const [page, setPage] = useState(0);
  const [sort, setSort] = useState<{ key: string; dir: 'asc' | 'desc' } | null>(null);

  const processed = useMemo(() => {
    let result = rows;
    const q = query.trim().toLowerCase();
    if (q && searchText) result = result.filter((row) => searchText(row).toLowerCase().includes(q));
    filters.forEach((filter, i) => {
      const value = filterValues[i];
      if (value && value !== 'all') result = result.filter((row) => filter.match(row, value));
    });
    if (sort) {
      const column = columns.find((c) => c.key === sort.key);
      if (column?.sortValue) {
        const get = column.sortValue;
        result = [...result].sort((a, b) => {
          const av = get(a);
          const bv = get(b);
          const cmp = av < bv ? -1 : av > bv ? 1 : 0;
          return sort.dir === 'asc' ? cmp : -cmp;
        });
      }
    }
    return result;
  }, [rows, query, filterValues, sort, columns, filters, searchText]);

  const pageCount = Math.max(1, Math.ceil(processed.length / pageSize));
  const currentPage = Math.min(page, pageCount - 1);
  const visible = processed.slice(currentPage * pageSize, (currentPage + 1) * pageSize);

  const toggleSort = (key: string) => {
    setSort((prev) => {
      if (!prev || prev.key !== key) return { key, dir: 'asc' };
      if (prev.dir === 'asc') return { key, dir: 'desc' };
      return null;
    });
  };

  const hasToolbar = Boolean(searchText) || filters.length > 0;

  return (
    <div>
      {hasToolbar && (
        <div className="flex flex-col gap-3 border-b border-ink-600 p-4 sm:flex-row sm:items-center">
          {searchText && (
            <div className="relative flex-1">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-500" />
              <Input
                aria-label="Rechercher dans le tableau"
                placeholder={searchPlaceholder}
                value={query}
                onChange={(e) => {
                  setQuery(e.target.value);
                  setPage(0);
                }}
                className="pl-9"
              />
            </div>
          )}
          {filters.map((filter, i) => (
            <Select
              key={filter.label}
              aria-label={filter.label}
              value={filterValues[i]}
              onChange={(e) => {
                const next = [...filterValues];
                next[i] = e.target.value;
                setFilterValues(next);
                setPage(0);
              }}
              className="sm:w-48"
            >
              <option value="all">{filter.label} : tous</option>
              {filter.options.map((o) => (
                <option key={o.value} value={o.value}>
                  {o.label}
                </option>
              ))}
            </Select>
          ))}
        </div>
      )}

      {processed.length === 0 ? (
        <EmptyState title={emptyTitle} description={emptyDescription} />
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full min-w-[640px] text-left text-sm">
            <caption className="sr-only">{caption}</caption>
            <thead>
              <tr className="border-b border-ink-600 text-xs uppercase tracking-wide text-slate-400">
                {columns.map((column) => {
                  const sortable = Boolean(column.sortValue);
                  const active = sort?.key === column.key;
                  return (
                    <th
                      key={column.key}
                      scope="col"
                      aria-sort={active ? (sort?.dir === 'asc' ? 'ascending' : 'descending') : undefined}
                      className={cn('whitespace-nowrap px-4 py-3 font-medium', column.className)}
                    >
                      {sortable ? (
                        <button
                          type="button"
                          onClick={() => toggleSort(column.key)}
                          className="flex items-center gap-1 uppercase tracking-wide hover:text-white"
                        >
                          {column.header}
                          {active &&
                            (sort?.dir === 'asc' ? (
                              <ArrowUp className="h-3 w-3" />
                            ) : (
                              <ArrowDown className="h-3 w-3" />
                            ))}
                        </button>
                      ) : (
                        column.header
                      )}
                    </th>
                  );
                })}
              </tr>
            </thead>
            <tbody className="divide-y divide-ink-600/70">
              {visible.map((row) => (
                <tr key={row.id} className="hover:bg-ink-700/40">
                  {columns.map((column) => (
                    <td key={column.key} className={cn('px-4 py-3 align-middle', column.className)}>
                      {column.render(row)}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {processed.length > pageSize && (
        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-ink-600 px-4 py-3 text-xs text-slate-400">
          <span>
            {currentPage * pageSize + 1}–{Math.min((currentPage + 1) * pageSize, processed.length)} sur{' '}
            {processed.length}
          </span>
          <div className="flex items-center gap-2">
            <Button
              variant="secondary"
              size="sm"
              disabled={currentPage === 0}
              onClick={() => setPage(currentPage - 1)}
              aria-label="Page précédente"
            >
              <ChevronLeft className="h-4 w-4" />
            </Button>
            <span>
              Page {currentPage + 1} / {pageCount}
            </span>
            <Button
              variant="secondary"
              size="sm"
              disabled={currentPage >= pageCount - 1}
              onClick={() => setPage(currentPage + 1)}
              aria-label="Page suivante"
            >
              <ChevronRight className="h-4 w-4" />
            </Button>
          </div>
        </div>
      )}
    </div>
  );
}
