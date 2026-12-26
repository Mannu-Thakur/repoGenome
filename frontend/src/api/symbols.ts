import { apiFetch } from './client';

export interface SymbolItem {
  id: string;
  name: string;
  qualified_name: string;
  symbol_type: string;
  file_record_id: string;
  file_id: string;
  file_path?: string;
  start_line?: number;
  end_line?: number;
  complexity?: number;
  signature?: string | null;
}

export const searchSymbols = (repoId: string, query = '') =>
  apiFetch<SymbolItem[]>(`/repositories/${repoId}/symbols?query=${encodeURIComponent(query)}`);

export const getSymbol = (repoId: string, symbolId: string) =>
  apiFetch<SymbolItem>(`/repositories/${repoId}/symbols/${encodeURIComponent(symbolId)}`);
