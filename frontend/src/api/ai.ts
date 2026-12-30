import { apiFetch } from './client';
import { QueryRequest, QueryResponse, ChatSession, Citation } from '../types';

export interface ChatHistoryMessage {
  id: string;
  role: 'user' | 'assistant' | string;
  content: string;
  created_at?: string | null;
}

export const createChatSession = (repoId: string) => 
  apiFetch<ChatSession>(`/repositories/${repoId}/chat/sessions`, {
    method: 'POST'
  });

export const listChatSessions = (repoId: string, limit = 20) =>
  apiFetch<ChatSession[]>(`/repositories/${repoId}/chat/sessions?limit=${limit}`);

export const getChatMessages = (sessionId: string, limit = 100) =>
  apiFetch<ChatHistoryMessage[]>(`/chat/sessions/${sessionId}/messages?limit=${limit}`);

export const renameChatSession = (sessionId: string, title: string) =>
  apiFetch<ChatSession>(`/chat/sessions/${sessionId}`, {
    method: 'PATCH',
    body: JSON.stringify({ title })
  });

export const deleteChatSession = (sessionId: string) =>
  apiFetch<{ status: string }>(`/chat/sessions/${sessionId}`, {
    method: 'DELETE'
  });

interface SourceEvidence {
  file_path: string;
  line_start?: number;
  line_end?: number;
  content_snippet?: string;
  graph_path?: { nodes: string[]; relationships: string[] };
}

type ApiCitation = Citation | { claim: string; evidence: SourceEvidence[] };

export function normalizeCitations(citations: ApiCitation[] = []): Citation[] {
  return citations.flatMap((item, i) => {
    if ('evidence' in item) {
      return item.evidence.map((source, j) => ({
        id: 'source-' + i + '-' + j,
        sourcePath: source.file_path,
        startLine: source.line_start,
        endLine: source.line_end,
        content: source.content_snippet,
        graphPath: source.graph_path ? {
          nodes: source.graph_path.nodes,
          edges: source.graph_path.relationships,
        } : undefined,
      }));
    }
    return [item];
  });
}

interface ChatReply {
  answer: string;
  confidence?: number;
  citations?: ApiCitation[];
  metadata?: { evidence?: QueryResponse['evidence'] };
}

export const sendMessage = async (sessionId: string, message: string, repoId?: string) => {
  const response = await apiFetch<ChatReply>(`/chat/sessions/${sessionId}/messages`, {
    method: 'POST',
    body: JSON.stringify({ message, repository_id: repoId })
  });
  return { ...response, citations: normalizeCitations(response.citations) };
};

export const askQuestion = async (repoId: string, question: QueryRequest): Promise<QueryResponse> => {
  const session = await createChatSession(repoId);
  const sessionId = session?.id || session?.session_id;
  if (!sessionId) throw new Error("Could not create chat session.");
  const response = await sendMessage(sessionId, question.query, repoId);
  return {
    answer: response.answer || 'No response generated.',
    citations: response.citations || [],
    evidence: response.metadata?.evidence || []
  };
};
