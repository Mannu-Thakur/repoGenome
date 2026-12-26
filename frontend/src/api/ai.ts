import { apiFetch } from './client';
import { QueryRequest, QueryResponse, ChatSession } from '../types';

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

export const sendMessage = (sessionId: string, message: string, repoId?: string) => 
  apiFetch<any>(`/chat/sessions/${sessionId}/messages`, {
    method: 'POST',
    body: JSON.stringify({ message, repository_id: repoId })
  });

export const askQuestion = async (repoId: string, question: QueryRequest): Promise<QueryResponse> => {
  const session = await createChatSession(repoId);
  const sessionId = session?.id || session?.session_id;
  const response = await sendMessage(sessionId!, question.query, repoId);
  return {
    answer: response.answer || 'No response generated.',
    citations: response.citations || [],
    evidence: response.metadata?.evidence || []
  };
};
