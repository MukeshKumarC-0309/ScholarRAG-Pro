import React, { useState } from 'react';
import { motion } from 'framer-motion';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import {
  AlertTriangle,
  Award,
  BarChart3,
  BookOpen,
  Loader2,
  Sparkles,
  Target,
  Trash2,
  TrendingUp,
} from 'lucide-react';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { api } from '../api';
import type { AnalyticsOverview, RevisionPlanItem } from '../types';

interface Props {
  analytics: AnalyticsOverview | null;
  onRefresh: () => Promise<void>;
  onPracticeTopics: (topics: string[]) => void;
  onGoToQuiz: () => void;
  onNotify: (msg: string, tone?: 'info' | 'success' | 'error') => void;
}

const STATUS_COLORS: Record<string, string> = {
  Critical: '#ef4444',
  'Needs Practice': '#f59e0b',
  Proficient: '#38bdf8',
  Mastered: '#22c55e',
};

export const AnalyticsDashboardView: React.FC<Props> = ({
  analytics,
  onRefresh,
  onPracticeTopics,
  onGoToQuiz,
  onNotify,
}) => {
  const [revisionPlan, setRevisionPlan] = useState<RevisionPlanItem[]>([]);
  const [loadingPlan, setLoadingPlan] = useState(false);

  const handleGeneratePlan = async () => {
    setLoadingPlan(true);
    try {
      const res = await api.generateRevisionPlan();
      setRevisionPlan(res.items);
      onNotify(`Generated personalized revision plan for ${res.items.length} weak topic(s)`, 'success');
    } catch (err: unknown) {
      onNotify(err instanceof Error ? err.message : 'Failed to build revision plan', 'error');
    } finally {
      setLoadingPlan(false);
    }
  };

  const handleReset = async () => {
    await api.clearAnalytics();
    setRevisionPlan([]);
    await onRefresh();
    onNotify('Analytics history reset', 'info');
  };

  if (!analytics || analytics.kpis.total_quizzes === 0) {
    return (
      <div className="glass-panel flex flex-col items-center justify-center rounded-2xl px-6 py-16 text-center">
        <BarChart3 className="mb-3 h-12 w-12 text-cyan-400" />
        <h3 className="text-xl font-bold text-white">Your Performance Dashboard Awaits</h3>
        <p className="mt-2 max-w-md text-sm text-slate-400">
          Complete a quiz in the Adaptive MCQ Arena to unlock your Exam Readiness Gauge, Topic Mastery Matrix, and
          Personalized Revision Roadmap.
        </p>
        <button
          onClick={onGoToQuiz}
          className="mt-5 rounded-xl bg-gradient-to-r from-cyan-500 to-blue-600 px-5 py-2.5 text-sm font-semibold text-white"
        >
          Launch Your First Quiz
        </button>
      </div>
    );
  }

  const { kpis, history, difficulty_breakdown, topic_mastery, weak_topics } = analytics;
  const trendData = history.map((h, i) => ({
    attempt: `#${i + 1}`,
    score: h.score_pct,
    title: h.title,
  }));

  return (
    <div className="space-y-6">
      {/* KPI Cards */}
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        {[
          { label: 'Quizzes Completed', value: kpis.total_quizzes, sub: 'Tracked in SQLite', icon: Target, color: 'text-cyan-400' },
          { label: 'Overall Accuracy', value: `${kpis.overall_accuracy}%`, sub: `${kpis.total_correct}/${kpis.total_questions} correct`, icon: TrendingUp, color: 'text-teal-400' },
          { label: 'Average Score', value: `${kpis.avg_score}%`, sub: 'Across all sessions', icon: BarChart3, color: 'text-indigo-400' },
          { label: 'Personal Best', value: `${kpis.best_score}%`, sub: 'Highest recorded score', icon: Award, color: 'text-emerald-400' },
        ].map((item, idx) => (
          <motion.div
            key={item.label}
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: idx * 0.05 }}
            className="glass-card rounded-2xl p-5"
          >
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold uppercase tracking-wider text-slate-400">{item.label}</span>
              <item.icon className={`h-4 w-4 ${item.color}`} />
            </div>
            <div className="mt-2 text-3xl font-extrabold text-white">{item.value}</div>
            <div className="mt-1 text-xs text-slate-400">{item.sub}</div>
          </motion.div>
        ))}
      </div>

      {/* Readiness Gauge + Score Trend + Difficulty Chart */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="glass-panel flex flex-col items-center justify-center rounded-2xl p-5">
          <h3 className="mb-3 text-xs font-bold uppercase tracking-wider text-slate-400">Exam Readiness Index</h3>
          <div className="relative flex h-40 w-40 items-center justify-center">
            <svg className="h-full w-full -rotate-90" viewBox="0 0 120 120">
              <circle cx="60" cy="60" r="50" fill="none" stroke="rgba(148,163,184,0.16)" strokeWidth="10" />
              <circle
                cx="60"
                cy="60"
                r="50"
                fill="none"
                stroke={kpis.overall_accuracy >= 75 ? '#22c55e' : kpis.overall_accuracy >= 50 ? '#f59e0b' : '#ef4444'}
                strokeWidth="10"
                strokeLinecap="round"
                strokeDasharray={314}
                strokeDashoffset={314 - (314 * kpis.overall_accuracy) / 100}
              />
            </svg>
            <div className="absolute text-center">
              <div className="text-3xl font-extrabold text-white">{kpis.overall_accuracy}%</div>
              <div className="text-[11px] font-semibold text-cyan-300">
                {kpis.overall_accuracy >= 75 ? 'Exam Ready' : kpis.overall_accuracy >= 50 ? 'Building Up' : 'Needs Focus'}
              </div>
            </div>
          </div>
        </div>

        <div className="glass-panel rounded-2xl p-5">
          <h3 className="mb-3 text-xs font-bold uppercase tracking-wider text-slate-400">Score Progression</h3>
          <div className="h-48">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={trendData}>
                <defs>
                  <linearGradient id="scoreGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#38bdf8" stopOpacity={0.45} />
                    <stop offset="95%" stopColor="#38bdf8" stopOpacity={0.02} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.12)" />
                <XAxis dataKey="attempt" stroke="#94a3b8" fontSize={11} />
                <YAxis domain={[0, 100]} stroke="#94a3b8" fontSize={11} />
                <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', borderRadius: 10 }} />
                <Area type="monotone" dataKey="score" stroke="#38bdf8" strokeWidth={2.5} fill="url(#scoreGrad)" />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="glass-panel rounded-2xl p-5">
          <h3 className="mb-3 text-xs font-bold uppercase tracking-wider text-slate-400">Accuracy by Difficulty</h3>
          <div className="h-48">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={difficulty_breakdown}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.12)" />
                <XAxis dataKey="difficulty" stroke="#94a3b8" fontSize={11} />
                <YAxis domain={[0, 100]} stroke="#94a3b8" fontSize={11} />
                <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', borderRadius: 10 }} />
                <Bar dataKey="accuracy_pct" radius={[6, 6, 0, 0]}>
                  {difficulty_breakdown.map((row) => (
                    <Cell
                      key={row.difficulty}
                      fill={row.difficulty === 'Easy' ? '#22c55e' : row.difficulty === 'Medium' ? '#f59e0b' : '#ef4444'}
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Topic Mastery Matrix */}
      {topic_mastery.length > 0 && (
        <div className="glass-panel rounded-2xl p-5">
          <h3 className="mb-4 text-sm font-bold uppercase tracking-wider text-slate-300">
            Difficulty-Weighted Topic Mastery Matrix
          </h3>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={topic_mastery} layout="vertical" margin={{ left: 20, right: 20 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.12)" />
                <XAxis type="number" domain={[0, 100]} stroke="#94a3b8" fontSize={11} />
                <YAxis type="category" dataKey="topic" width={140} stroke="#cbd5e1" fontSize={11} />
                <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', borderRadius: 10 }} />
                <Bar dataKey="weighted_mastery_pct" radius={[0, 8, 8, 0]}>
                  {topic_mastery.map((m) => (
                    <Cell key={m.topic} fill={STATUS_COLORS[m.status] || '#38bdf8'} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      )}

      {/* Weak Topics & AI Personalized Revision Coach */}
      <div className="glass-panel rounded-2xl p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h3 className="text-base font-bold text-white">Weak-Topic Identification & Revision Coach</h3>
            <p className="text-xs text-slate-400">
              Topics below 75% difficulty-weighted mastery are flagged with exact study pages.
            </p>
          </div>
          <div className="flex gap-2">
            {weak_topics.length > 0 && (
              <button
                onClick={handleGeneratePlan}
                disabled={loadingPlan}
                className="flex items-center gap-2 rounded-xl bg-gradient-to-r from-cyan-500 to-indigo-600 px-4 py-2 text-xs font-bold text-white shadow-lg shadow-cyan-500/20"
              >
                {loadingPlan ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Sparkles className="h-3.5 w-3.5" />}
                Generate AI Revision Plan
              </button>
            )}
            <button
              onClick={handleReset}
              className="flex items-center gap-1.5 rounded-xl border border-rose-500/30 bg-rose-500/10 px-3 py-2 text-xs font-semibold text-rose-300 hover:bg-rose-500/20"
            >
              <Trash2 className="h-3.5 w-3.5" /> Reset
            </button>
          </div>
        </div>

        {weak_topics.length === 0 ? (
          <div className="rounded-xl border border-emerald-500/30 bg-emerald-500/10 p-4 text-sm text-emerald-200">
            Excellent work! Every tested topic is currently at Proficient or Mastered (&ge; 75%).
          </div>
        ) : (
          <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
            {weak_topics.map((w) => (
              <div key={w.topic} className="glass-card flex items-center justify-between gap-3 rounded-xl p-4">
                <div>
                  <div className="flex items-center gap-2">
                    <AlertTriangle className="h-4 w-4 text-amber-400" />
                    <span className="font-semibold text-white">{w.topic}</span>
                    <span
                      className="rounded-full px-2 py-0.5 text-[11px] font-bold"
                      style={{
                        backgroundColor: `${STATUS_COLORS[w.status]}22`,
                        color: STATUS_COLORS[w.status],
                      }}
                    >
                      {w.weighted_mastery_pct}%
                    </span>
                  </div>
                  <p className="mt-1 text-xs text-slate-400">
                    {w.correct}/{w.attempts} correct • Refs: {w.source_refs.slice(0, 2).join(', ') || 'Notes'}
                  </p>
                </div>
                <button
                  onClick={() => onPracticeTopics([w.topic])}
                  className="shrink-0 rounded-lg bg-cyan-500/20 px-3 py-1.5 text-xs font-semibold text-cyan-200 ring-1 ring-cyan-500/35 hover:bg-cyan-500/30"
                >
                  Practice
                </button>
              </div>
            ))}
          </div>
        )}

        {revisionPlan.length > 0 && (
          <div className="space-y-3 pt-2">
            <h4 className="text-sm font-bold text-cyan-300">Personalized Revision Roadmap</h4>
            {revisionPlan.map((item) => (
              <div key={item.topic} className="rounded-xl border border-slate-800 bg-slate-900/75 p-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-bold text-white">
                    {item.topic} ({item.mastery_pct}% Mastery)
                  </span>
                  <span className="rounded-full bg-purple-500/20 px-2.5 py-0.5 text-[11px] font-semibold text-purple-200">
                    {item.priority}
                  </span>
                </div>
                {item.recommended_pages.length > 0 && (
                  <p className="mt-1.5 flex items-center gap-1.5 text-xs text-cyan-300">
                    <BookOpen className="h-3.5 w-3.5" />
                    Recommended Pages: {item.recommended_pages.join(' • ')}
                  </p>
                )}
                <div className="md-content mt-2 text-xs text-slate-300">
                  <ReactMarkdown remarkPlugins={[remarkGfm]}>{item.action_plan}</ReactMarkdown>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
};
