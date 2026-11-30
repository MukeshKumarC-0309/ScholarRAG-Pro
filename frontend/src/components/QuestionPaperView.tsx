import React, { useEffect, useState } from 'react';
import { motion } from 'framer-motion';
import {
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Download,
  FileSpreadsheet,
  FileText,
  Loader2,
  Plus,
  Sparkles,
  Trash2,
} from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { api } from '../api';
import type { DocumentsResponse, GeneratedPaper, PYQAnalysis, SectionBlueprint } from '../types';

interface Props {
  docsData: DocumentsResponse | null;
  paper: GeneratedPaper | null;
  setPaper: (p: GeneratedPaper | null) => void;
  onNotify: (msg: string, tone?: 'info' | 'success' | 'error') => void;
  onGoToDocs: () => void;
}

const EXAM_PRESETS = ['Midsem', 'Endsem', 'PYQ Mock', 'Unit Quiz', 'Custom'] as const;
const DIFF_COLORS: Record<string, string> = {
  Easy: '#22c55e',
  Medium: '#f59e0b',
  Hard: '#ef4444',
};

export const QuestionPaperView: React.FC<Props> = ({
  docsData,
  paper,
  setPaper,
  onNotify,
  onGoToDocs,
}) => {
  const [examType, setExamType] = useState<string>('Endsem');
  const [courseTitle, setCourseTitle] = useState('Computer Science Core');
  const [courseCode, setCourseCode] = useState('CS301');
  const [institution, setInstitution] = useState('Department of Computer Science & Engineering');
  const [duration, setDuration] = useState(180);
  const [easyPct, setEasyPct] = useState(30);
  const [mediumPct, setMediumPct] = useState(45);
  const [sections, setSections] = useState<SectionBlueprint[]>([]);
  const [pyqGuided, setPyqGuided] = useState(true);
  const [pyqAnalysis, setPyqAnalysis] = useState<PYQAnalysis | null>(null);
  const [showBlueprint, setShowBlueprint] = useState(false);
  const [showPyqPanel, setShowPyqPanel] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [activeSubTab, setActiveSubTab] = useState<'paper' | 'answers' | 'analytics'>('paper');

  const hardPct = Math.max(0, 100 - easyPct - mediumPct);

  useEffect(() => {
    api.getBlueprint(examType).then((bp) => {
      setDuration(bp.duration_minutes);
      setSections(bp.sections);
    });
  }, [examType]);

  useEffect(() => {
    api.getPyqAnalysis().then((res) => {
      setPyqAnalysis(res.has_pyq ? res.analysis : null);
    });
  }, [docsData]);

  const totalMarks = sections.reduce((sum, s) => sum + s.num_questions * s.marks_per_question, 0);
  const totalQuestions = sections.reduce((sum, s) => sum + s.num_questions, 0);

  const handleGenerate = async () => {
    setGenerating(true);
    try {
      const result = await api.generatePaper({
        exam_type: examType,
        course_title: courseTitle,
        course_code: courseCode,
        institution,
        duration_minutes: duration,
        easy_pct: easyPct,
        medium_pct: mediumPct,
        hard_pct: hardPct,
        sections,
        selected_docs: [],
        focus_topics: [],
        pyq_guided: pyqGuided && Boolean(pyqAnalysis),
      });
      setPaper(result);
      setActiveSubTab('paper');
      onNotify(`Generated ${result.exam_type} paper (${result.total_marks} Marks)`, 'success');
    } catch (err: unknown) {
      onNotify(err instanceof Error ? err.message : 'Generation failed', 'error');
    } finally {
      setGenerating(false);
    }
  };

  if (!docsData || docsData.documents.length === 0) {
    return (
      <div className="glass-panel flex flex-col items-center justify-center rounded-2xl px-6 py-16 text-center">
        <FileText className="mb-3 h-12 w-12 text-indigo-400" />
        <h3 className="text-xl font-bold text-white">Upload Course Notes to Generate Exam Papers</h3>
        <p className="mt-2 max-w-md text-sm text-slate-400">
          Load your PDFs or the Demo Course Pack in the Knowledge Base to generate Midsem, Endsem, and PYQ-guided mock papers.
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

  return (
    <div className="space-y-6">
      {/* PYQ Intelligence Collapsible Banner */}
      {pyqAnalysis && pyqAnalysis.detected_questions_count > 0 && (
        <div className="glass-panel rounded-2xl border-purple-500/30 p-5">
          <button
            onClick={() => setShowPyqPanel((v) => !v)}
            className="flex w-full items-center justify-between text-left"
          >
            <div className="flex items-center gap-3">
              <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-purple-500/20 text-purple-300 ring-1 ring-purple-500/30">
                <Sparkles className="h-4 w-4" />
              </span>
              <div>
                <h3 className="text-sm font-bold text-white">
                  PYQ Intelligence Active ({pyqAnalysis.pyq_files.length} paper,{' '}
                  {pyqAnalysis.detected_questions_count} past questions analyzed)
                </h3>
                <p className="text-xs text-slate-400">
                  Click to inspect recurring high-weightage topics & historical marks patterns
                </p>
              </div>
            </div>
            {showPyqPanel ? <ChevronUp className="h-5 w-5 text-slate-400" /> : <ChevronDown className="h-5 w-5 text-slate-400" />}
          </button>

          {showPyqPanel && (
            <div className="mt-5 grid grid-cols-1 gap-6 border-t border-slate-800 pt-5 lg:grid-cols-2">
              <div className="h-56">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart
                    data={pyqAnalysis.top_recurring_topics.slice(0, 8).map(([topic, freq]) => ({
                      topic,
                      freq,
                    }))}
                    layout="vertical"
                  >
                    <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.12)" />
                    <XAxis type="number" stroke="#94a3b8" fontSize={11} />
                    <YAxis type="category" dataKey="topic" width={120} stroke="#cbd5e1" fontSize={11} />
                    <Tooltip
                      contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', borderRadius: 10 }}
                    />
                    <Bar dataKey="freq" fill="#a855f7" radius={[0, 6, 6, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
              <div className="space-y-3 text-xs">
                <div>
                  <span className="font-bold uppercase tracking-wider text-slate-400">Marks Pattern</span>
                  <div className="mt-2 flex flex-wrap gap-2">
                    {Object.entries(pyqAnalysis.marks_pattern).map(([k, v]) => (
                      <span key={k} className="rounded-lg bg-purple-500/15 px-3 py-1 font-semibold text-purple-200">
                        {k}: {v} Qs
                      </span>
                    ))}
                  </div>
                </div>
                <div>
                  <span className="font-bold uppercase tracking-wider text-slate-400">Bloom Profile</span>
                  <div className="mt-2 flex flex-wrap gap-2">
                    {Object.entries(pyqAnalysis.bloom_distribution).map(([k, v]) => (
                      <span key={k} className="rounded-lg bg-cyan-500/15 px-3 py-1 font-semibold text-cyan-200">
                        {k}: {v}
                      </span>
                    ))}
                  </div>
                </div>
              </div>
            </div>
          )}
        </div>
      )}

      {/* Configuration Studio */}
      <div className="glass-panel rounded-2xl p-6 space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-lg font-bold text-white">Question Paper Studio (Step 3)</h2>
            <p className="text-xs text-slate-400">
              Configure Midsem, Endsem, or PYQ-guided mock papers with Answer Keys & Marking Rubrics.
            </p>
          </div>
          <div className="flex flex-wrap gap-1.5 rounded-xl bg-slate-900/80 p-1 ring-1 ring-slate-700/60">
            {EXAM_PRESETS.map((preset) => (
              <button
                key={preset}
                onClick={() => setExamType(preset)}
                className={`rounded-lg px-3.5 py-1.5 text-xs font-semibold transition-all ${
                  examType === preset
                    ? 'bg-gradient-to-r from-cyan-500 to-indigo-600 text-white shadow'
                    : 'text-slate-400 hover:text-white'
                }`}
              >
                {preset}
              </button>
            ))}
          </div>
        </div>

        {/* Metadata inputs */}
        <div className="grid grid-cols-1 gap-4 md:grid-cols-4">
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-400">Course Title</label>
            <input
              value={courseTitle}
              onChange={(e) => setCourseTitle(e.target.value)}
              className="w-full rounded-xl border border-slate-700 bg-slate-900/80 px-3 py-2 text-sm text-white focus:border-cyan-500 focus:outline-none"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-400">Course Code</label>
            <input
              value={courseCode}
              onChange={(e) => setCourseCode(e.target.value)}
              className="w-full rounded-xl border border-slate-700 bg-slate-900/80 px-3 py-2 text-sm text-white focus:border-cyan-500 focus:outline-none"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-400">Institution / Dept</label>
            <input
              value={institution}
              onChange={(e) => setInstitution(e.target.value)}
              className="w-full rounded-xl border border-slate-700 bg-slate-900/80 px-3 py-2 text-sm text-white focus:border-cyan-500 focus:outline-none"
            />
          </div>
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-400">Duration (mins)</label>
            <input
              type="number"
              min={20}
              max={300}
              step={15}
              value={duration}
              onChange={(e) => setDuration(Number(e.target.value))}
              className="w-full rounded-xl border border-slate-700 bg-slate-900/80 px-3 py-2 text-sm text-white focus:border-cyan-500 focus:outline-none"
            />
          </div>
        </div>

        {/* Difficulty Sliders & Visual Bar */}
        <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-4">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <span className="text-xs font-bold uppercase tracking-wider text-slate-300">
              Difficulty Distribution
            </span>
            <label className="inline-flex cursor-pointer items-center gap-2 text-xs text-slate-300">
              <input
                type="checkbox"
                checked={pyqGuided}
                disabled={!pyqAnalysis}
                onChange={(e) => setPyqGuided(e.target.checked)}
                className="rounded border-slate-600 bg-slate-800 text-cyan-500"
              />
              Align with PYQ Weightage
            </label>
          </div>

          {/* Animated stacked difficulty bar */}
          <div className="mb-4 flex h-2.5 w-full overflow-hidden rounded-full bg-slate-800">
            <div style={{ width: `${easyPct}%` }} className="bg-emerald-500 transition-all duration-300" />
            <div style={{ width: `${mediumPct}%` }} className="bg-amber-500 transition-all duration-300" />
            <div style={{ width: `${hardPct}%` }} className="bg-rose-500 transition-all duration-300" />
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <div>
              <div className="flex justify-between text-xs">
                <span className="font-semibold text-emerald-400">Easy</span>
                <span className="text-slate-300">{easyPct}%</span>
              </div>
              <input
                type="range"
                min={0}
                max={100}
                step={5}
                value={easyPct}
                onChange={(e) => {
                  const v = Number(e.target.value);
                  setEasyPct(v);
                  if (v + mediumPct > 100) setMediumPct(100 - v);
                }}
                className="mt-1 w-full accent-emerald-500"
              />
            </div>
            <div>
              <div className="flex justify-between text-xs">
                <span className="font-semibold text-amber-400">Medium</span>
                <span className="text-slate-300">{mediumPct}%</span>
              </div>
              <input
                type="range"
                min={0}
                max={100 - easyPct}
                step={5}
                value={mediumPct}
                onChange={(e) => setMediumPct(Number(e.target.value))}
                className="mt-1 w-full accent-amber-500"
              />
            </div>
            <div className="flex flex-col justify-center rounded-lg bg-slate-950/60 px-3 py-2">
              <span className="text-xs font-semibold text-rose-400">Hard (Auto-balanced)</span>
              <span className="text-lg font-extrabold text-white">{hardPct}%</span>
            </div>
          </div>
        </div>

        {/* Collapsible Section Blueprint Builder */}
        <div>
          <button
            onClick={() => setShowBlueprint((v) => !v)}
            className="flex items-center gap-2 text-xs font-semibold text-cyan-300 hover:text-cyan-200"
          >
            {showBlueprint ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
            Customize Sections & Marks Blueprint ({sections.length} sections • {totalQuestions} Qs • {totalMarks} Marks)
          </button>

          {showBlueprint && (
            <div className="mt-3 space-y-2.5">
              {sections.map((sec, idx) => (
                <div
                  key={idx}
                  className="grid grid-cols-1 items-center gap-2 rounded-xl border border-slate-800 bg-slate-900/60 p-3 md:grid-cols-12"
                >
                  <input
                    value={sec.title}
                    onChange={(e) =>
                      setSections((prev) =>
                        prev.map((s, i) => (i === idx ? { ...s, title: e.target.value } : s))
                      )
                    }
                    className="rounded-lg border border-slate-700 bg-slate-950/70 px-2.5 py-1.5 text-xs text-white md:col-span-5"
                  />
                  <input
                    type="number"
                    min={1}
                    max={15}
                    value={sec.num_questions}
                    onChange={(e) =>
                      setSections((prev) =>
                        prev.map((s, i) =>
                          i === idx ? { ...s, num_questions: Math.max(1, Number(e.target.value)) } : s
                        )
                      )
                    }
                    className="rounded-lg border border-slate-700 bg-slate-950/70 px-2.5 py-1.5 text-xs text-white md:col-span-2"
                    title="Questions"
                  />
                  <input
                    type="number"
                    min={1}
                    max={25}
                    value={sec.marks_per_question}
                    onChange={(e) =>
                      setSections((prev) =>
                        prev.map((s, i) =>
                          i === idx ? { ...s, marks_per_question: Math.max(1, Number(e.target.value)) } : s
                        )
                      )
                    }
                    className="rounded-lg border border-slate-700 bg-slate-950/70 px-2.5 py-1.5 text-xs text-white md:col-span-2"
                    title="Marks each"
                  />
                  <label className="flex items-center gap-1.5 text-xs text-slate-300 md:col-span-2">
                    <input
                      type="checkbox"
                      checked={sec.has_internal_choice}
                      onChange={(e) =>
                        setSections((prev) =>
                          prev.map((s, i) =>
                            i === idx ? { ...s, has_internal_choice: e.target.checked } : s
                          )
                        )
                      }
                    />
                    Internal OR
                  </label>
                  <button
                    onClick={() => setSections((prev) => prev.filter((_, i) => i !== idx))}
                    disabled={sections.length <= 1}
                    className="flex justify-center rounded-lg p-1.5 text-slate-400 hover:bg-rose-500/15 hover:text-rose-400 disabled:opacity-30 md:col-span-1"
                  >
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              ))}
              <button
                onClick={() =>
                  setSections((prev) => [
                    ...prev,
                    {
                      title: `Section ${String.fromCharCode(65 + prev.length)} - Extended Questions`,
                      question_type: 'Analytical',
                      num_questions: 2,
                      marks_per_question: 5,
                      has_internal_choice: false,
                    },
                  ])
                }
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-900/70 px-3 py-1.5 text-xs font-semibold text-slate-200 hover:border-cyan-500/50"
              >
                <Plus className="h-3.5 w-3.5" /> Add Section
              </button>
            </div>
          )}
        </div>

        {/* Generate CTA */}
        <button
          onClick={handleGenerate}
          disabled={generating}
          className="flex w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-cyan-500 via-blue-600 to-indigo-600 py-3.5 text-sm font-bold text-white shadow-xl shadow-cyan-500/20 transition-all hover:brightness-110 active:scale-[0.99] disabled:opacity-60"
        >
          {generating ? <Loader2 className="h-4 w-4 animate-spin" /> : <Sparkles className="h-4 w-4" />}
          {generating
            ? 'Authoring Grounded Paper, Answer Key & Rubrics...'
            : `Generate ${examType} Paper (${totalQuestions} Questions • ${totalMarks} Marks)`}
        </button>
      </div>

      {/* Generated Paper Output */}
      {paper && (
        <motion.div
          initial={{ opacity: 0, y: 12 }}
          animate={{ opacity: 1, y: 0 }}
          className="glass-panel rounded-2xl p-6 space-y-5"
        >
          {/* Export Bar */}
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-800 pb-4">
            <div className="flex gap-1.5 rounded-xl bg-slate-900/80 p-1 ring-1 ring-slate-700/60">
              {(
                [
                  ['paper', 'Question Paper'],
                  ['answers', 'Answer Key & Rubric'],
                  ['analytics', 'Blueprint Analytics'],
                ] as const
              ).map(([tab, label]) => (
                <button
                  key={tab}
                  onClick={() => setActiveSubTab(tab)}
                  className={`rounded-lg px-3.5 py-1.5 text-xs font-semibold transition-all ${
                    activeSubTab === tab
                      ? 'bg-cyan-500/25 text-cyan-200 ring-1 ring-cyan-400/40'
                      : 'text-slate-400 hover:text-white'
                  }`}
                >
                  {label}
                </button>
              ))}
            </div>

            <div className="flex flex-wrap gap-2">
              <a
                href={api.getExportUrl(paper.paper_id, 'pdf')}
                className="inline-flex items-center gap-1.5 rounded-lg bg-cyan-500/20 px-3 py-1.5 text-xs font-semibold text-cyan-200 ring-1 ring-cyan-500/30 hover:bg-cyan-500/30"
              >
                <Download className="h-3.5 w-3.5" /> Paper PDF
              </a>
              <a
                href={api.getExportUrl(paper.paper_id, 'answer_key_pdf')}
                className="inline-flex items-center gap-1.5 rounded-lg bg-emerald-500/20 px-3 py-1.5 text-xs font-semibold text-emerald-200 ring-1 ring-emerald-500/30 hover:bg-emerald-500/30"
              >
                <CheckCircle2 className="h-3.5 w-3.5" /> Answer Key PDF
              </a>
              <a
                href={api.getExportUrl(paper.paper_id, 'markdown')}
                className="inline-flex items-center gap-1.5 rounded-lg bg-slate-800 px-3 py-1.5 text-xs font-semibold text-slate-200 hover:bg-slate-700"
              >
                <FileSpreadsheet className="h-3.5 w-3.5" /> Markdown
              </a>
              <a
                href={api.getExportUrl(paper.paper_id, 'json')}
                className="inline-flex items-center gap-1.5 rounded-lg bg-slate-800 px-3 py-1.5 text-xs font-semibold text-slate-200 hover:bg-slate-700"
              >
                JSON
              </a>
            </div>
          </div>

          {activeSubTab === 'paper' && (
            <div className="space-y-6">
              <div className="rounded-2xl border border-slate-700 bg-slate-950/70 p-5 text-center">
                <h3 className="text-lg font-extrabold uppercase tracking-wide text-white">
                  {paper.institution}
                </h3>
                <p className="mt-1 text-sm font-semibold text-cyan-300">
                  {paper.exam_type} Examination — {paper.course_title} ({paper.course_code})
                </p>
                <div className="mt-3 flex flex-wrap justify-center gap-2 text-xs">
                  <span className="rounded-full bg-slate-800 px-3 py-1 text-slate-300">
                    ID: {paper.paper_id}
                  </span>
                  <span className="rounded-full bg-blue-500/20 px-3 py-1 text-blue-200">
                    Duration: {paper.duration_minutes} mins
                  </span>
                  <span className="rounded-full bg-teal-500/20 px-3 py-1 text-teal-200">
                    Max Marks: {paper.total_marks}
                  </span>
                  {paper.pyq_aligned && (
                    <span className="rounded-full bg-purple-500/20 px-3 py-1 text-purple-200">
                      PYQ-Aligned
                    </span>
                  )}
                </div>
              </div>

              {paper.sections.map((sec, sIdx) => (
                <div key={sIdx} className="space-y-3">
                  <div className="flex items-baseline justify-between border-b border-slate-800 pb-2">
                    <h4 className="text-base font-bold text-white">{sec.title}</h4>
                    <span className="text-xs font-semibold text-cyan-300">{sec.instructions}</span>
                  </div>
                  {sec.questions.map((q) => (
                    <div key={q.q_number} className="glass-card rounded-xl p-4">
                      <div className="flex items-start justify-between gap-4">
                        <p className="text-sm leading-relaxed text-slate-100">
                          <span className="font-bold text-cyan-300">{q.q_number}.</span> {q.question_text}
                        </p>
                        <span className="shrink-0 rounded-lg bg-slate-800 px-2.5 py-1 text-xs font-bold text-white">
                          [{q.marks}M]
                        </span>
                      </div>
                      {q.or_alternative && (
                        <div className="mt-3 rounded-lg border border-slate-800 bg-slate-950/60 p-3 text-sm text-slate-300">
                          <span className="mr-2 font-bold text-amber-400">OR</span>
                          {q.or_alternative}
                        </div>
                      )}
                      <div className="mt-3 flex flex-wrap gap-1.5 text-[11px] font-semibold">
                        <span
                          className="rounded-full px-2.5 py-0.5"
                          style={{
                            backgroundColor: `${DIFF_COLORS[q.difficulty]}22`,
                            color: DIFF_COLORS[q.difficulty],
                          }}
                        >
                          {q.difficulty}
                        </span>
                        <span className="rounded-full bg-blue-500/15 px-2.5 py-0.5 text-blue-300">
                          {q.bloom_level}
                        </span>
                        <span className="rounded-full bg-slate-800 px-2.5 py-0.5 text-slate-300">
                          {q.topic}
                        </span>
                      </div>
                    </div>
                  ))}
                </div>
              ))}
            </div>
          )}

          {activeSubTab === 'answers' && (
            <div className="space-y-4">
              {paper.sections.flatMap((sec) => sec.questions).map((q) => (
                <div key={q.q_number} className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <h4 className="text-sm font-bold text-white">
                      {q.q_number} ({q.marks}M) — {q.topic}
                    </h4>
                    <span className="text-xs text-cyan-300">
                      Source: [{q.source_doc}, p. {q.source_page}]
                    </span>
                  </div>
                  <p className="mt-2 text-xs text-slate-400">{q.question_text}</p>
                  <div className="mt-3 rounded-lg bg-slate-950/70 p-3 text-sm leading-relaxed text-slate-200">
                    {q.model_answer}
                  </div>
                  {q.marking_rubric.length > 0 && (
                    <div className="mt-3 flex flex-wrap gap-2">
                      {q.marking_rubric.map((pt, i) => (
                        <span
                          key={i}
                          className="rounded-lg bg-emerald-500/10 px-2.5 py-1 text-xs text-emerald-300 ring-1 ring-emerald-500/20"
                        >
                          {pt.criterion}: <strong>{pt.marks}M</strong>
                        </span>
                      ))}
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}

          {activeSubTab === 'analytics' && (
            <div className="grid grid-cols-1 gap-6 md:grid-cols-2">
              <div className="h-64 rounded-xl bg-slate-900/50 p-4">
                <h4 className="mb-2 text-xs font-bold uppercase tracking-wider text-slate-400">
                  Difficulty Split
                </h4>
                <ResponsiveContainer width="100%" height="90%">
                  <PieChart>
                    <Pie
                      data={Object.entries(paper.difficulty_breakdown).map(([name, value]) => ({
                        name,
                        value,
                      }))}
                      dataKey="value"
                      nameKey="name"
                      innerRadius={45}
                      outerRadius={78}
                    >
                      {Object.keys(paper.difficulty_breakdown).map((k) => (
                        <Cell key={k} fill={DIFF_COLORS[k] || '#38bdf8'} />
                      ))}
                    </Pie>
                    <Tooltip
                      contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', borderRadius: 10 }}
                    />
                  </PieChart>
                </ResponsiveContainer>
              </div>
              <div className="h-64 rounded-xl bg-slate-900/50 p-4">
                <h4 className="mb-2 text-xs font-bold uppercase tracking-wider text-slate-400">
                  Bloom Taxonomy Coverage
                </h4>
                <ResponsiveContainer width="100%" height="90%">
                  <BarChart
                    data={Object.entries(paper.bloom_breakdown).map(([level, count]) => ({
                      level,
                      count,
                    }))}
                  >
                    <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.12)" />
                    <XAxis dataKey="level" stroke="#94a3b8" fontSize={11} />
                    <YAxis stroke="#94a3b8" fontSize={11} />
                    <Tooltip
                      contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', borderRadius: 10 }}
                    />
                    <Bar dataKey="count" fill="#38bdf8" radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          )}
        </motion.div>
      )}
    </div>
  );
};
