export function escapeCsvCell(value: unknown): string {
  if (typeof value === 'number' && Number.isFinite(value)) {
    return `"${value}"`;
  }
  const raw = String(value ?? '').replace(/[\r\n]+/g, ' ');
  const neutralized = /^\s*[=+\-@\t]/.test(raw) ? `'${raw}` : raw;
  return `"${neutralized.replace(/"/g, '""')}"`;
}
