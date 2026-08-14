import { apiFetch } from './client';
import { QueryRequest, QueryResponse, ChatSession } from '../types';

export const createChatSession = (repoId: string) => 
  apiFetch<ChatSession>(`/repositories/${repoId}/chat/sessions`, {
    method: 'POST'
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
