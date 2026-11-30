import React, { useEffect, useState } from 'react';
import { motion } from 'framer-motion';
import {
  CheckCircle2,
  Clock,
  HelpCircle,
  Loader2,
  Play,
  RotateCcw,
  Sparkles,
  Target,
  XCircle,
} from 'lucide-react';
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { api } from '../api';
import type { AnalyticsOverview, DocumentsResponse, MCQQuiz, QuizEvaluation } from '../types';

interface Props {
  docsData: DocumentsResponse | null;
  analytics: AnalyticsOverview | null;
  queuedTopics: string[];
  clearQueuedTopics: () => void;
  onQuizCompleted: () => Promise<void>;
  onNotify: (msg: string, tone?: 'info' | 'success' | 'error') => void;
  onGoToDocs: () => void;
}

const LETTERS = ['A', 'B', 'C', 'D'];

export const MCQQuizView: React.FC<Props> = ({
  docsData,
  analytics,
  queuedTopics,
  clearQueuedTopics,
  onQuizCompleted,
  onNotify,
  onGoToDocs,
}) => {
  const [numQ, setNumQ] = useState(6);
  const [difficulty, setDifficulty] = useState('Mixed');
  const [style, setStyle] = useState('Mixed');
  const [focusTopics, setFocusTopics] = useState<string[]>([]);
  const [generating, setGenerating] = useState(false);
  const [submitting, setSubmitting] = useState(false);

  const [quiz, setQuiz] = useState<MCQQuiz | null>(null);
  const [answers, setAnswers] = useState<Record<string, number | null>>({});
  const [hintsOpen, setHintsOpen] = useState<Record<string, boolean>>({});
  const [elapsed, setElapsed] = useState(0);
  const [evaluation, setEvaluation] = useState<QuizEvaluation | null>(null);

  useEffect(() => {
    if (queuedTopics.length > 0) {
      setFocusTopics(queuedTopics);
      clearQueuedTopics();
    }
  }, [queuedTopics, clearQueuedTopics]);

  useEffect(() => {
    if (!quiz || evaluation) return;
    const timer = window.setInterval(() => setElapsed((t) => t + 1), 1000);
    return () => window.clearInterval(timer);
  }, [quiz, evaluation]);

  const weakTopics = (analytics?.weak_topics || []).map((w) => w.topic);
  const allTopics = Array.from(new Set([...weakTopics, ...(docsData?.all_topics || [])])).slice(0, 14);

  const startQuiz = async (overrideTopics?: string[], customTitle?: string) => {
    setGenerating(true);
    try {
      const target = overrideTopics ?? focusTopics;
      const q = await api.generateQuiz({
        num_questions: numQ,
        difficulty,
        style,
        selected_docs: [],
        focus_topics: target,
        title:
          customTitle ||
          (target.length ? `Targeted Quiz: ${target.slice(0, 2).join(', ')}` : 'Full-Syllabus Practice Quiz'),
      });
      setQuiz(q);
      setAnswers({});
      setHintsOpen({});
      setElapsed(0);
      setEvaluation(null);
      onNotify(`Quiz ready: ${q.questions.length} grounded questions`, 'success');
    } catch (err: unknown) {
      onNotify(err instanceof Error ? err.message : 'Quiz generation failed', 'error');
    } finally {
      setGenerating(false);
    }
  };

  const handleSubmit = async () => {
    if (!quiz) return;
    setSubmitting(true);
    try {
      const res = await api.submitQuiz(quiz.quiz_id, answers, elapsed);
      setEvaluation(res);
      await onQuizCompleted();
      onNotify(`Quiz graded: ${res.score_pct}% (${res.correct_count}/${res.total_questions})`, 'success');
    } catch (err: unknown) {
      onNotify(err instanceof Error ? err.message : 'Submission failed', 'error');
    } finally {
      setSubmitting(false);
    }
  };

  if (!docsData || docsData.documents.length === 0) {
    return (
      <div className="glass-panel flex flex-col items-center justify-center rounded-2xl px-6 py-16 text-center">
        <Target className="mb-3 h-12 w-12 text-cyan-400" />
        <h3 className="text-xl font-bold text-white">Index Study Material to Launch Quizzes</h3>
        <p className="mt-2 max-w-md text-sm text-slate-400">
          Upload PDFs or load the Demo Course Pack to generate interactive MCQs with weak-topic tracking.
        </p>
        <button
          onClick={onGoToDocs}
          className="mt-5 rounded-xl bg-gradient-to-r from-cyan-500 to-blue-600 px-5 py-2.5 text-sm font-semibold text-white"
        >
          Go to Knowledge Base
        </button>
      </div>
    );
  }

  const answeredCount = quiz
    ? quiz.questions.filter((q) => answers[q.id] !== undefined && answers[q.id] !== null).length
    : 0;

  return (
    <div className="space-y-6">
      {/* Quiz Configurator */}
      {!quiz && (
        <div className="glass-panel rounded-2xl p-6 space-y-5">
          <div>
            <h2 className="text-lg font-bold text-white">Adaptive MCQ Arena</h2>
            <p className="text-xs text-slate-400">
              Generate grounded quizzes from your course notes or target weak topics directly.
            </p>
          </div>

          <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
            <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-4">
              <div className="flex justify-between text-xs font-semibold text-slate-300">
                <span>Question Count</span>
                <span className="text-cyan-400">{numQ} Questions</span>
              </div>
              <input
                type="range"
                min={3}
                max={15}
                value={numQ}
                onChange={(e) => setNumQ(Number(e.target.value))}
                className="mt-3 w-full accent-cyan-500"
              />
            </div>

            <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-4">
              <label className="mb-2 block text-xs font-semibold text-slate-300">Difficulty</label>
              <div className="grid grid-cols-4 gap-1">
                {['Mixed', 'Easy', 'Medium', 'Hard'].map((d) => (
                  <button
                    key={d}
                    onClick={() => setDifficulty(d)}
                    className={`rounded-lg py-1.5 text-xs font-semibold transition-all ${
                      difficulty === d
                        ? 'bg-cyan-500/25 text-cyan-200 ring-1 ring-cyan-400/50'
                        : 'bg-slate-950/60 text-slate-400 hover:text-white'
                    }`}
                  >
                    {d}
                  </button>
                ))}
              </div>
            </div>

            <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-4">
              <label className="mb-2 block text-xs font-semibold text-slate-300">Question Style</label>
              <select
                value={style}
                onChange={(e) => setStyle(e.target.value)}
                className="w-full rounded-lg border border-slate-700 bg-slate-950/70 px-3 py-1.5 text-xs text-white focus:border-cyan-500 focus:outline-none"
              >
                <option value="Mixed">Mixed</option>
                <option value="Conceptual">Conceptual</option>
                <option value="Application">Application</option>
                <option value="Scenario / Numerical">Scenario / Numerical</option>
              </select>
            </div>
          </div>

          {allTopics.length > 0 && (
            <div>
              <span className="mb-2 block text-xs font-semibold text-slate-400">
                Focus Topics (optional — click to toggle)
              </span>
              <div className="flex flex-wrap gap-2">
                {allTopics.map((topic) => {
                  const selected = focusTopics.includes(topic);
                  const isWeak = weakTopics.includes(topic);
                  return (
                    <button
                      key={topic}
                      onClick={() =>
                        setFocusTopics((prev) =>
                          prev.includes(topic) ? prev.filter((x) => x !== topic) : [...prev, topic]
                        )
                      }
                      className={`rounded-full px-3 py-1 text-xs font-semibold transition-all ${
                        selected
                          ? 'bg-cyan-500 text-slate-950 shadow'
                          : isWeak
                          ? 'bg-rose-500/15 text-rose-300 ring-1 ring-rose-500/35 hover:bg-rose-500/25'
                          : 'bg-slate-900/70 text-slate-300 ring-1 ring-slate-700/70 hover:text-white'
                      }`}
                    >
                      {topic}
                      {isWeak ? ' (Weak)' : ''}
                    </button>
                  );
                })}
              </div>
            </div>
          )}

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <button
              onClick={() => startQuiz()}
              disabled={generating}
              className="flex items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-cyan-500 via-blue-600 to-indigo-600 py-3.5 text-sm font-bold text-white shadow-xl shadow-cyan-500/20 transition-all hover:brightness-110 disabled:opacity-60 sm:col-span-2"
            >
              {generating ? <Loader2 className="h-4 w-4 animate-spin" /> : <Play className="h-4 w-4" />}
              {generating ? 'Crafting Grounded MCQs...' : 'Start Interactive Quiz'}
            </button>
            <button
              onClick={() => startQuiz(weakTopics.slice(0, 5), 'Targeted Weak-Topic Remedial Quiz')}
              disabled={generating || weakTopics.length === 0}
              className="flex items-center justify-center gap-2 rounded-xl border border-amber-500/40 bg-amber-500/15 py-3.5 text-sm font-bold text-amber-200 transition-colors hover:bg-amber-500/25 disabled:opacity-40"
            >
              <Sparkles className="h-4 w-4" /> Target Weak Topics
            </button>
          </div>
        </div>
      )}

      {/* Active Quiz Runner */}
      {quiz && !evaluation && (
        <div className="space-y-5">
          <div className="glass-panel sticky top-3 z-20 flex flex-wrap items-center justify-between gap-4 rounded-2xl px-5 py-3.5">
            <div>
              <h3 className="text-sm font-bold text-white">{quiz.title}</h3>
              <p className="text-xs text-slate-400">
                Answered {answeredCount} of {quiz.questions.length}
              </p>
            </div>
            <div className="flex flex-1 items-center gap-3 px-4">
              <div className="h-2.5 flex-1 overflow-hidden rounded-full bg-slate-800">
                <div
                  style={{ width: `${(answeredCount / Math.max(1, quiz.questions.length)) * 100}%` }}
                  className="h-full bg-gradient-to-r from-cyan-400 to-indigo-500 transition-all duration-300"
                />
              </div>
            </div>
            <div className="flex items-center gap-2 rounded-xl bg-slate-900/90 px-3 py-1.5 text-xs font-bold text-cyan-300 ring-1 ring-slate-700">
              <Clock className="h-3.5 w-3.5" />
              {Math.floor(elapsed / 60)}:{String(elapsed % 60).padStart(2, '0')}
            </div>
          </div>

          {quiz.questions.map((q, idx) => (
            <motion.div
              key={q.id}
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: idx * 0.04 }}
              className="glass-panel rounded-2xl p-5"
            >
              <div className="flex flex-wrap items-start justify-between gap-2">
                <p className="text-sm font-semibold leading-relaxed text-white">
                  <span className="mr-2 text-cyan-400">Q{idx + 1}.</span>
                  {q.question}
                </p>
                <div className="flex gap-1.5 text-[11px] font-semibold">
                  <span className="rounded-full bg-slate-800 px-2.5 py-0.5 text-slate-300">{q.topic}</span>
                  <span className="rounded-full bg-indigo-500/20 px-2.5 py-0.5 text-indigo-300">
                    {q.difficulty}
                  </span>
                </div>
              </div>

              <div className="mt-4 grid grid-cols-1 gap-2.5 sm:grid-cols-2">
                {q.options.map((opt, oIdx) => {
                  const chosen = answers[q.id] === oIdx;
                  return (
                    <button
                      key={oIdx}
                      onClick={() => setAnswers((prev) => ({ ...prev, [q.id]: oIdx }))}
                      className={`flex items-start gap-3 rounded-xl border p-3.5 text-left text-xs transition-all ${
                        chosen
                          ? 'border-cyan-400 bg-cyan-500/15 text-white shadow-md shadow-cyan-500/10'
                          : 'border-slate-800 bg-slate-900/60 text-slate-300 hover:border-slate-600 hover:bg-slate-900'
                      }`}
                    >
                      <span
                        className={`flex h-6 w-6 shrink-0 items-center justify-center rounded-lg text-xs font-bold ${
                          chosen ? 'bg-cyan-400 text-slate-950' : 'bg-slate-800 text-slate-300'
                        }`}
                      >
                        {LETTERS[oIdx]}
                      </span>
                      <span className="leading-relaxed">{opt}</span>
                    </button>
                  );
                })}
              </div>

              {q.hint && (
                <div className="mt-3">
                  <button
                    onClick={() => setHintsOpen((prev) => ({ ...prev, [q.id]: !prev[q.id] }))}
                    className="inline-flex items-center gap-1 text-xs font-medium text-amber-300 hover:text-amber-200"
                  >
                    <HelpCircle className="h-3.5 w-3.5" />
                    {hintsOpen[q.id] ? 'Hide Hint' : 'Show Hint'}
                  </button>
                  {hintsOpen[q.id] && (
                    <p className="mt-1.5 rounded-lg bg-amber-500/10 px-3 py-2 text-xs text-amber-200">
                      {q.hint}
                    </p>
                  )}
                </div>
              )}
            </motion.div>
          ))}

          <button
            onClick={handleSubmit}
            disabled={submitting}
            className="flex w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-emerald-500 to-cyan-600 py-3.5 text-sm font-bold text-white shadow-xl shadow-emerald-500/20 hover:brightness-110 disabled:opacity-60"
          >
            {submitting ? <Loader2 className="h-4 w-4 animate-spin" /> : <CheckCircle2 className="h-4 w-4" />}
            Submit Quiz & Analyze Performance
          </button>
        </div>
      )}

      {/* Graded Results Screen */}
      {quiz && evaluation && (
        <motion.div
          initial={{ opacity: 0, scale: 0.98 }}
          animate={{ opacity: 1, scale: 1 }}
          className="space-y-6"
        >
          <div className="glass-panel grid grid-cols-1 items-center gap-6 rounded-2xl p-6 md:grid-cols-3">
            {/* Animated SVG Score Ring */}
            <div className="flex flex-col items-center">
              <div className="relative flex h-36 w-36 items-center justify-center">
                <svg className="h-full w-full -rotate-90" viewBox="0 0 120 120">
                  <circle cx="60" cy="60" r="50" fill="none" stroke="rgba(148,163,184,0.18)" strokeWidth="10" />
                  <circle
                    cx="60"
                    cy="60"
                    r="50"
                    fill="none"
                    stroke={evaluation.score_pct >= 75 ? '#22c55e' : evaluation.score_pct >= 50 ? '#f59e0b' : '#ef4444'}
                    strokeWidth="10"
                    strokeLinecap="round"
                    strokeDasharray={314}
                    strokeDashoffset={314 - (314 * evaluation.score_pct) / 100}
                  />
                </svg>
                <div className="absolute text-center">
                  <div className="text-3xl font-extrabold text-white">{evaluation.score_pct}%</div>
                  <div className="text-[11px] text-slate-400">
                    {evaluation.correct_count}/{evaluation.total_questions} Correct
                  </div>
                </div>
              </div>
              <p className="mt-2 text-xs text-slate-400">Completed in {Math.round(evaluation.duration_seconds)}s</p>
            </div>

            {/* Topic Accuracy Chart */}
            <div className="h-48 md:col-span-2">
              <h4 className="mb-2 text-xs font-bold uppercase tracking-wider text-slate-400">
                Topic Accuracy Breakdown
              </h4>
              <ResponsiveContainer width="100%" height="90%">
                <BarChart
                  data={Object.entries(evaluation.topic_scores).map(([topic, s]) => ({
                    topic,
                    accuracy: s.accuracy,
                  }))}
                  layout="vertical"
                >
                  <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.12)" />
                  <XAxis type="number" domain={[0, 100]} stroke="#94a3b8" fontSize={11} />
                  <YAxis type="category" dataKey="topic" width={120} stroke="#cbd5e1" fontSize={11} />
                  <Tooltip
                    contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', borderRadius: 10 }}
                  />
                  <Bar dataKey="accuracy" fill="#38bdf8" radius={[0, 6, 6, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          {/* Question-by-Question Review */}
          <div className="space-y-3">
            {evaluation.outcomes.map((out, idx) => {
              const qObj = quiz.questions.find((q) => q.id === out.question_id);
              return (
                <div
                  key={out.question_id}
                  className={`rounded-2xl border p-4 ${
                    out.is_correct
                      ? 'border-emerald-500/30 bg-emerald-500/5'
                      : 'border-rose-500/30 bg-rose-500/5'
                  }`}
                >
                  <div className="flex items-start justify-between gap-3">
                    <div className="flex items-start gap-2.5">
                      {out.is_correct ? (
                        <CheckCircle2 className="mt-0.5 h-5 w-5 shrink-0 text-emerald-400" />
                      ) : (
                        <XCircle className="mt-0.5 h-5 w-5 shrink-0 text-rose-400" />
                      )}
                      <div>
                        <p className="text-sm font-semibold text-white">
                          Q{idx + 1}. {out.question_text}
                        </p>
                        {qObj && (
                          <p className="mt-1.5 text-xs text-slate-300">
                            <strong>Correct Answer:</strong> {LETTERS[out.correct_index]}.{' '}
                            {qObj.options[out.correct_index]}
                          </p>
                        )}
                        <p className="mt-1 text-xs leading-relaxed text-slate-400">{out.explanation}</p>
                        <p className="mt-1.5 text-[11px] font-medium text-cyan-300">
                          Source: [{out.source_doc}, p. {out.source_page}]
                        </p>
                      </div>
                    </div>
                  </div>
                </div>
              );
            })}
          </div>

          <button
            onClick={() => {
              setQuiz(null);
              setEvaluation(null);
            }}
            className="flex w-full items-center justify-center gap-2 rounded-xl border border-slate-700 bg-slate-900/80 py-3 text-sm font-semibold text-white hover:border-cyan-500/50"
          >
            <RotateCcw className="h-4 w-4" /> Take Another Quiz
          </button>
        </motion.div>
      )}
    </div>
  );
};
