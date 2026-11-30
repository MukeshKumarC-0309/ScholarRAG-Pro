import type {
  AnalyticsOverview,
  ChatSource,
  DocumentsResponse,
  GeneratedPaper,
  HealthStatus,
  MCQQuiz,
  PYQAnalysis,
  QuizEvaluation,
  RevisionPlanItem,
  SectionBlueprint,
} from './types';

async function request<T>(url: string, options?: RequestInit): Promise<T> {
  const res = await fetch(url, options);
  if (!res.ok) {
    let msg = `Request failed (${res.status})`;
    try {
      const err = await res.json();
      if (err?.detail) msg = err.detail;
    } catch {
      // ignore
    }
    throw new Error(msg);
  }
  return res.json();
}

export const api = {
  getHealth: () => request<HealthStatus>('/api/health'),

  updateSettings: (api_key: string, model: string) =>
    request<{ gemini_configured: boolean; model: string }>('/api/settings', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ api_key, model }),
    }),

  getDocuments: () => request<DocumentsResponse>('/api/documents'),

  uploadDocuments: (
    files: File[],
    docType: 'study_material' | 'pyq' | 'syllabus',
    chunkSize = 850,
    chunkOverlap = 160
  ) => {
    const fd = new FormData();
    files.forEach((f) => fd.append('files', f));
    fd.append('doc_type', docType);
    fd.append('chunk_size', String(chunkSize));
    fd.append('chunk_overlap', String(chunkOverlap));
    return request<{ indexed_count: number; chunks_added: number; skipped: string[] }>(
      '/api/documents/upload',
      { method: 'POST', body: fd }
    );
  },

  loadDemoPack: () =>
    request<{ indexed_count: number; chunks_added: number }>('/api/documents/demo', {
      method: 'POST',
    }),

  deleteDocument: (docId: string) =>
    request<{ removed: string }>(`/api/documents/${encodeURIComponent(docId)}`, {
      method: 'DELETE',
    }),

  clearDocuments: () =>
    request<{ cleared: boolean }>('/api/documents', { method: 'DELETE' }),

  streamChat: async (
    payload: {
      query: string;
      mode: string;
      top_k: number;
      doc_names: string[];
      history: { role: string; content: string }[];
    },
    handlers: {
      onMeta: (meta: { confidence: number; mode: string; used_fallback: boolean; sources: ChatSource[] }) => void;
      onToken: (token: string) => void;
      onError: (msg: string) => void;
      onDone: () => void;
    }
  ) => {
    const res = await fetch('/api/chat/stream', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    if (!res.ok || !res.body) {
      throw new Error(`Stream failed (${res.status})`);
    }
    const reader = res.body.getReader();
    const decoder = new TextDecoder();
    let buffer = '';

    while (true) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const parts = buffer.split('\n\n');
      buffer = parts.pop() || '';
      for (const part of parts) {
        const line = part.trim();
        if (!line.startsWith('data:')) continue;
        const data = JSON.parse(line.slice(5).trim());
        if (data.type === 'meta') handlers.onMeta(data);
        else if (data.type === 'token') handlers.onToken(data.text);
        else if (data.type === 'error') handlers.onError(data.message);
        else if (data.type === 'done') handlers.onDone();
      }
    }
  },

  getPyqAnalysis: () =>
    request<{ has_pyq: boolean; analysis: PYQAnalysis | null }>('/api/papers/pyq-analysis'),

  getBlueprint: (examType: string) =>
    request<{ exam_type: string; duration_minutes: number; sections: SectionBlueprint[] }>(
      `/api/papers/blueprint/${encodeURIComponent(examType)}`
    ),

  generatePaper: (payload: {
    exam_type: string;
    course_title: string;
    course_code: string;
    institution: string;
    duration_minutes: number;
    easy_pct: number;
    medium_pct: number;
    hard_pct: number;
    sections: SectionBlueprint[];
    selected_docs: string[];
    focus_topics: string[];
    pyq_guided: boolean;
  }) =>
    request<GeneratedPaper>('/api/papers/generate', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),

  getExportUrl: (paperId: string, fmt: 'pdf' | 'answer_key_pdf' | 'markdown' | 'json') =>
    `/api/papers/${encodeURIComponent(paperId)}/export/${fmt}`,

  generateQuiz: (payload: {
    num_questions: number;
    difficulty: string;
    style: string;
    selected_docs: string[];
    focus_topics: string[];
    title: string;
  }) =>
    request<MCQQuiz>('/api/quiz/generate', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),

  submitQuiz: (quiz_id: string, answers: Record<string, number | null>, duration_seconds: number) =>
    request<QuizEvaluation>('/api/quiz/submit', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ quiz_id, answers, duration_seconds }),
    }),

  getAnalytics: () => request<AnalyticsOverview>('/api/analytics/overview'),

  generateRevisionPlan: () =>
    request<{ items: RevisionPlanItem[] }>('/api/analytics/revision-plan', {
      method: 'POST',
    }),

  clearAnalytics: () =>
    request<{ cleared: boolean }>('/api/analytics', { method: 'DELETE' }),
};
