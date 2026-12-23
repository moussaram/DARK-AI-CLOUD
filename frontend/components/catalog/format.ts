export const ND = 'Information non documentée';

export function orND(value: string | number | null | undefined, suffix = ''): string {
  return value === null || value === undefined || value === '' ? ND : `${value}${suffix}`;
}

export function listOrND(values: string[] | null | undefined): string {
  return values && values.length > 0 ? values.join(', ') : ND;
}

// Numéro de version lu dans le nom officiel (ex. « Qwen2.5-Coder-7B » → 2.5) ; jamais déduit d'ailleurs.
export function versionFromName(name: string | null | undefined): string | null {
  if (!name) return null;
  const dotted = name.match(/(?:^|[^\d.])v?(\d+(?:\.\d+)+)(?![\d.])/);
  if (dotted) return dotted[1];
  const attached = name.match(/[A-Za-z](\d+)(?=-|$)/);
  return attached ? attached[1] : null;
}

export const commercialLabel: Record<string, string> = {
  yes: 'Usage commercial autorisé par la licence',
  no: 'Usage commercial interdit par la licence',
  unknown: 'Conditions à vérifier dans le texte de la licence',
};
