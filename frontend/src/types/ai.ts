export enum QueryType {
  ARCHITECTURE = 'ARCHITECTURE',
  EXPLANATION = 'EXPLANATION',
  REFACTORING = 'REFACTORING',
  BUG_HUNT = 'BUG_HUNT',
  GENERAL = 'GENERAL'
}

export interface Citation {
  id: string;
  file?: string;
  sourcePath?: string;
  startLine?: number;
  endLine?: number;
  lineNumber?: number;
  symbol?: string;
  text?: string;
  content?: string;
  graphPath?: {
    nodes: string[];
    edges: string[];
  };
}

export interface Evidence {
  type: string;
  content: string;
  confidence: number;
}

export interface QueryRequest {
  query: string;
  type?: QueryType;
  contextFiles?: string[];
  contextSymbols?: string[];
}

export interface QueryResponse {
  answer: string;
  citations: Citation[];
  evidence: Evidence[];
}

export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant' | 'system';
  content: string;
  timestamp: string;
  citations?: Citation[];
}

export interface ChatSession {
  id?: string;
  session_id?: string;
  repositoryId?: string;
  repository_id?: string;
  messages?: ChatMessage[];
  createdAt?: string;
  updatedAt?: string;
}
