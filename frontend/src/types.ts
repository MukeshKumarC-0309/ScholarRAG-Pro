export interface HealthStatus {
  status: string;
  gemini_configured: boolean;
  model: string;
  available_models: string[];
  study_modes: string[];
  embedding_backend: string;
  total_documents: number;
  total_chunks: number;
  total_quizzes: number;
  avg_score: number;
}

export interface DocumentRecord {
  doc_id: string;
  doc_name: string;
  doc_type: 'study_material' | 'pyq' | 'syllabus';
  file_hash: string;
  total_pages: number;
  total_chunks: number;
  total_words: number;
  topics: string[];
  ingested_at: string;
}

export interface ChunkPreview {
  chunk_id: string;
  doc_name: string;
  doc_type: string;
  page_number: number;
  section_heading: string;
  topics: string[];
  word_count: number;
  text: string;
}

export interface DocumentsResponse {
  documents: DocumentRecord[];
  stats: {
    total_documents: number;
    total_pages: number;
    total_chunks: number;
    total_words: number;
    pyq_count: number;
  };
  top_topics: { topic: string; count: number }[];
  all_topics: string[];
  chunks_preview: ChunkPreview[];
}

export interface ChatSource {
  citation: string;
  doc_name: string;
  page_number: number;
  section: string;
  score: number;
  dense_score: number;
  lexical_score: number;
  snippet: string;
}

export interface ChatMessage {
  id: string;
  role: 'user' | 'assistant';
  content: string;
  sources?: ChatSource[];
  confidence?: number;
  mode?: string;
  streaming?: boolean;
}

export interface SectionBlueprint {
  title: string;
  question_type: string;
  num_questions: number;
  marks_per_question: number;
  has_internal_choice: boolean;
}

export interface MarkingPoint {
  criterion: string;
  marks: number;
}

export interface QuestionItem {
  q_number: string;
  question_text: string;
  marks: number;
  difficulty: 'Easy' | 'Medium' | 'Hard';
  bloom_level: string;
  topic: string;
  source_doc: string;
  source_page: number;
  or_alternative: string;
  model_answer: string;
  key_terms: string[];
  marking_rubric: MarkingPoint[];
}

export interface PaperSection {
  title: string;
  instructions: string;
  marks_per_question: number;
  questions: QuestionItem[];
}

export interface GeneratedPaper {
  paper_id: string;
  exam_type: string;
  course_title: string;
  course_code: string;
  institution: string;
  duration_minutes: number;
  total_marks: number;
  general_instructions: string[];
  sections: PaperSection[];
  pyq_aligned: boolean;
  used_fallback: boolean;
  created_at: string;
  difficulty_breakdown: Record<string, number>;
  bloom_breakdown: Record<string, number>;
  topic_marks_breakdown: Record<string, number>;
}

export interface PYQAnalysis {
  pyq_files: string[];
  detected_questions_count: number;
  marks_pattern: Record<string, number>;
  top_recurring_topics: [string, number][];
  bloom_distribution: Record<string, number>;
  section_summary: string[];
  sample_questions: string[];
}

export interface MCQQuestion {
  id: string;
  question: string;
  options: string[];
  correct_index: number;
  explanation: string;
  hint: string;
  topic: string;
  difficulty: 'Easy' | 'Medium' | 'Hard';
  bloom_level: string;
  source_doc: string;
  source_page: number;
}

export interface MCQQuiz {
  quiz_id: string;
  title: string;
  difficulty: string;
  style: string;
  focus_topics: string[];
  questions: MCQQuestion[];
  used_fallback: boolean;
  created_at: string;
}

export interface QuestionOutcome {
  question_id: string;
  question_text: string;
  topic: string;
  difficulty: string;
  selected_index: number | null;
  correct_index: number;
  is_correct: boolean;
  source_doc: string;
  source_page: number;
  explanation: string;
}

export interface QuizEvaluation {
  quiz_id: string;
  title: string;
  total_questions: number;
  correct_count: number;
  score_pct: number;
  duration_seconds: number;
  topic_scores: Record<string, { correct: number; total: number; accuracy: number }>;
  difficulty_scores: Record<string, { correct: number; total: number; accuracy: number }>;
  outcomes: QuestionOutcome[];
  completed_at: string;
}

export interface TopicMastery {
  topic: string;
  attempts: number;
  correct: number;
  accuracy_pct: number;
  weighted_mastery_pct: number;
  status: 'Critical' | 'Needs Practice' | 'Proficient' | 'Mastered';
  source_refs: string[];
}

export interface RevisionPlanItem {
  topic: string;
  mastery_pct: number;
  status: string;
  priority: string;
  recommended_pages: string[];
  action_plan: string;
}

export interface AnalyticsOverview {
  kpis: {
    total_quizzes: number;
    total_questions: number;
    total_correct: number;
    avg_score: number;
    best_score: number;
    overall_accuracy: number;
  };
  history: {
    id: number;
    quiz_id: string;
    title: string;
    total_questions: number;
    correct_count: number;
    score_pct: number;
    duration_seconds: number;
    completed_at: string;
  }[];
  difficulty_breakdown: {
    difficulty: string;
    attempts: number;
    correct: number;
    accuracy_pct: number;
  }[];
  topic_mastery: TopicMastery[];
  weak_topics: TopicMastery[];
}
