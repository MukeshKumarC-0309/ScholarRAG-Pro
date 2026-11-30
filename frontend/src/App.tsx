import React, { useCallback, useEffect, useState } from 'react';
import { AnimatePresence, motion } from 'framer-motion';
import {
  BarChart3,
  BookOpen,
  CheckCircle2,
  FileText,
  GraduationCap,
  KeyRound,
  MessageSquare,
  Package,
  Settings,
  Target,
  X,
} from 'lucide-react';
import { api } from './api';
import { AnalyticsDashboardView } from './components/AnalyticsDashboardView';
import { ChatbotView } from './components/ChatbotView';
import { DynamicBackground } from './components/DynamicBackground';
import { KnowledgeBaseView } from './components/KnowledgeBaseView';
import { MCQQuizView } from './components/MCQQuizView';
import { QuestionPaperView } from './components/QuestionPaperView';
import type {
  AnalyticsOverview,
  ChatMessage,
  DocumentsResponse,
  GeneratedPaper,
  HealthStatus,
} from './types';

type TabKey = 'documents' | 'chat' | 'papers' | 'quiz' | 'analytics';

export const App: React.FC = () => {
  const [activeTab, setActiveTab] = useState<TabKey>('documents');
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [docsData, setDocsData] = useState<DocumentsResponse | null>(null);
  const [analytics, setAnalytics] = useState<AnalyticsOverview | null>(null);

  const [chatMessages, setChatMessages] = useState<ChatMessage[]>([]);
  const [generatedPaper, setGeneratedPaper] = useState<GeneratedPaper | null>(null);
  const [queuedTopics, setQueuedTopics] = useState<string[]>([]);

  const [settingsOpen, setSettingsOpen] = useState(false);
  const [apiKeyInput, setApiKeyInput] = useState('');
  const [modelInput, setModelInput] = useState('gemini-4-hydrogen');
  const [toast, setToast] = useState<{ msg: string; tone: 'info' | 'success' | 'error' } | null>(null);

  const notify = useCallback((msg: string, tone: 'info' | 'success' | 'error' = 'info') => {
    setToast({ msg, tone });
    window.setTimeout(() => {
      setToast((curr) => (curr?.msg === msg ? null : curr));
    }, 4000);
  }, []);

  const refreshAll = useCallback(async () => {
    try {
      const [h, d, a] = await Promise.all([
        api.getHealth(),
        api.getDocuments(),
        api.getAnalytics(),
      ]);
      setHealth(h);
      setDocsData(d);
      setAnalytics(a);
      setModelInput(h.model);
    } catch {
      notify('Unable to reach FastAPI backend on port 8000', 'error');
    }
  }, [notify]);

  useEffect(() => {
    refreshAll();
  }, [refreshAll]);

  const handleSaveSettings = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const res = await api.updateSettings(apiKeyInput, modelInput);
      setSettingsOpen(false);
      await refreshAll();
      notify(
        res.gemini_configured
          ? `Gemini API connected (${res.model})`
          : 'Switched to Offline Demo Mode',
        'success'
      );
    } catch (err: unknown) {
      notify(err instanceof Error ? err.message : 'Failed to save settings', 'error');
    }
  };

  const navItems: { key: TabKey; label: string; icon: React.ComponentType<{ className?: string }> }[] = [
    { key: 'documents', label: 'Knowledge Base', icon: BookOpen },
    { key: 'chat', label: 'RAG Study Tutor', icon: MessageSquare },
    { key: 'papers', label: 'Exam Paper Studio', icon: FileText },
    { key: 'quiz', label: 'MCQ Arena', icon: Target },
    { key: 'analytics', label: 'Analytics Coach', icon: BarChart3 },
  ];

  const steps = [
    { label: '1. Knowledge Base', done: (docsData?.stats.total_documents || 0) > 0, tab: 'documents' as TabKey },
    { label: '2. RAG Tutor', done: chatMessages.length > 0, tab: 'chat' as TabKey },
    { label: '3. Exam Studio', done: Boolean(generatedPaper), tab: 'papers' as TabKey },
    { label: '4. Quiz & Mastery', done: (analytics?.kpis.total_quizzes || 0) > 0, tab: 'analytics' as TabKey },
  ];

  return (
    <div className="relative min-h-screen text-slate-100">
      <DynamicBackground />

      {/* Top Glass Header */}
      <header className="sticky top-0 z-30 border-b border-slate-800/80 bg-slate-950/70 backdrop-blur-xl">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-5 py-3.5">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-cyan-400 via-blue-500 to-indigo-600 text-white shadow-lg shadow-cyan-500/25">
              <GraduationCap className="h-6 w-6" />
            </div>
            <div>
              <h1 className="text-lg font-extrabold tracking-tight text-white">ScholarRAG Pro</h1>
              <p className="text-[11px] font-medium text-slate-400">
                React + FastAPI Academic RAG, Exam Studio & Adaptive Quiz Suite
              </p>
            </div>
          </div>

          {/* Primary Navigation Pills */}
          <nav className="flex flex-wrap items-center gap-1 rounded-2xl bg-slate-900/80 p-1.5 ring-1 ring-slate-800">
            {navItems.map((item) => {
              const Icon = item.icon;
              const active = activeTab === item.key;
              return (
                <button
                  key={item.key}
                  onClick={() => setActiveTab(item.key)}
                  className={`relative flex items-center gap-2 rounded-xl px-3.5 py-2 text-xs font-semibold transition-colors ${
                    active ? 'text-white' : 'text-slate-400 hover:text-slate-200'
                  }`}
                >
                  {active && (
                    <motion.span
                      layoutId="nav-pill"
                      className="absolute inset-0 -z-10 rounded-xl bg-gradient-to-r from-cyan-500/90 to-indigo-600/90 shadow-md shadow-cyan-500/20"
                      transition={{ type: 'spring', bounce: 0.2, duration: 0.45 }}
                    />
                  )}
                  <Icon className="h-4 w-4" />
                  <span className="hidden sm:inline">{item.label}</span>
                </button>
              );
            })}
          </nav>

          {/* Status & Settings Button */}
          <div className="flex items-center gap-2.5">
            <button
              onClick={() => setSettingsOpen(true)}
              className={`flex items-center gap-2 rounded-xl px-3.5 py-2 text-xs font-semibold transition-all ${
                health?.gemini_configured
                  ? 'bg-emerald-500/15 text-emerald-300 ring-1 ring-emerald-500/35 hover:bg-emerald-500/25'
                  : 'bg-amber-500/15 text-amber-200 ring-1 ring-amber-500/35 hover:bg-amber-500/25'
              }`}
            >
              <Settings className="h-3.5 w-3.5" />
              {health?.gemini_configured ? `Gemini Live (${health.model})` : 'API Key / Demo Mode'}
            </button>
          </div>
        </div>
      </header>

      {/* Main Content Container */}
      <main className="mx-auto max-w-7xl px-5 py-6">
        {/* Interactive 4-Step Workflow Progress Bar */}
        <div className="mb-6 grid grid-cols-2 gap-3 sm:grid-cols-4">
          {steps.map((step) => (
            <button
              key={step.label}
              onClick={() => setActiveTab(step.tab)}
              className={`glass-card flex items-center justify-between rounded-xl px-4 py-2.5 text-left transition-all ${
                step.done ? 'border-emerald-500/35' : ''
              }`}
            >
              <span className="text-xs font-semibold text-slate-200">{step.label}</span>
              <CheckCircle2
                className={`h-4 w-4 ${step.done ? 'text-emerald-400' : 'text-slate-600'}`}
              />
            </button>
          ))}
        </div>

        {/* Instant Onboarding Banner when Empty */}
        {docsData && docsData.stats.total_documents === 0 && activeTab !== 'documents' && (
          <div className="mb-6 flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-cyan-500/30 bg-cyan-500/10 px-5 py-3.5">
            <p className="text-xs font-medium text-cyan-100">
              Your Knowledge Base is empty. Load the 4-PDF Demo Course Pack (DSA, OS, DBMS & CS301 PYQ) to explore every feature immediately.
            </p>
            <button
              onClick={async () => {
                await api.loadDemoPack();
                await refreshAll();
                notify('Demo Course Pack indexed!', 'success');
              }}
              className="inline-flex items-center gap-2 rounded-xl bg-cyan-500 px-4 py-2 text-xs font-bold text-slate-950 hover:bg-cyan-400"
            >
              <Package className="h-3.5 w-3.5" /> Load Demo Pack
            </button>
          </div>
        )}

        {/* Animated Active View */}
        <AnimatePresence mode="wait">
          <motion.div
            key={activeTab}
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: -8 }}
            transition={{ duration: 0.22 }}
          >
            {activeTab === 'documents' && (
              <KnowledgeBaseView data={docsData} onRefresh={refreshAll} onNotify={notify} />
            )}
            {activeTab === 'chat' && (
              <ChatbotView
                docsData={docsData}
                studyModes={health?.study_modes || ['Balanced Academic']}
                messages={chatMessages}
                setMessages={setChatMessages}
                onGoToDocs={() => setActiveTab('documents')}
              />
            )}
            {activeTab === 'papers' && (
              <QuestionPaperView
                docsData={docsData}
                paper={generatedPaper}
                setPaper={setGeneratedPaper}
                onNotify={notify}
                onGoToDocs={() => setActiveTab('documents')}
              />
            )}
            {activeTab === 'quiz' && (
              <MCQQuizView
                docsData={docsData}
                analytics={analytics}
                queuedTopics={queuedTopics}
                clearQueuedTopics={() => setQueuedTopics([])}
                onQuizCompleted={refreshAll}
                onNotify={notify}
                onGoToDocs={() => setActiveTab('documents')}
              />
            )}
            {activeTab === 'analytics' && (
              <AnalyticsDashboardView
                analytics={analytics}
                onRefresh={refreshAll}
                onPracticeTopics={(topics) => {
                  setQueuedTopics(topics);
                  setActiveTab('quiz');
                }}
                onGoToQuiz={() => setActiveTab('quiz')}
                onNotify={notify}
              />
            )}
          </motion.div>
        </AnimatePresence>
      </main>

      {/* Gemini Settings Modal */}
      <AnimatePresence>
        {settingsOpen && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/75 p-4 backdrop-blur-sm"
          >
            <motion.form
              initial={{ scale: 0.94, opacity: 0 }}
              animate={{ scale: 1, opacity: 1 }}
              exit={{ scale: 0.94, opacity: 0 }}
              onSubmit={handleSaveSettings}
              className="glass-panel w-full max-w-md rounded-2xl p-6 space-y-4"
            >
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <KeyRound className="h-5 w-5 text-cyan-400" />
                  <h3 className="text-base font-bold text-white">Gemini API Configuration</h3>
                </div>
                <button
                  type="button"
                  onClick={() => setSettingsOpen(false)}
                  className="rounded-lg p-1 text-slate-400 hover:bg-slate-800 hover:text-white"
                >
                  <X className="h-4 w-4" />
                </button>
              </div>

              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-300">Gemini API Key</label>
                <input
                  type="password"
                  value={apiKeyInput}
                  onChange={(e) => setApiKeyInput(e.target.value)}
                  placeholder="Paste your GEMINI_API_KEY (leave blank for Offline Demo)"
                  className="w-full rounded-xl border border-slate-700 bg-slate-900/90 px-3 py-2.5 text-sm text-white focus:border-cyan-500 focus:outline-none"
                />
              </div>

              <div>
                <label className="mb-1 block text-xs font-semibold text-slate-300">Gemini Model</label>
                <select
                  value={modelInput}
                  onChange={(e) => setModelInput(e.target.value)}
                  className="w-full rounded-xl border border-slate-700 bg-slate-900/90 px-3 py-2.5 text-sm text-white focus:border-cyan-500 focus:outline-none"
                >
                  {(health?.available_models || ['gemini-4-hydrogen']).map((m) => (
                    <option key={m} value={m}>
                      {m}
                    </option>
                  ))}
                </select>
              </div>

              <div className="rounded-xl bg-slate-900/70 p-3 text-xs text-slate-400">
                Embedding Backend: <span className="font-semibold text-cyan-300">{health?.embedding_backend}</span>
              </div>

              <button
                type="submit"
                className="w-full rounded-xl bg-gradient-to-r from-cyan-500 to-indigo-600 py-2.5 text-sm font-bold text-white shadow-lg shadow-cyan-500/20"
              >
                Save & Apply
              </button>
            </motion.form>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Floating Toast Notification */}
      <AnimatePresence>
        {toast && (
          <motion.div
            initial={{ opacity: 0, y: 24 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0, y: 24 }}
            className={`fixed bottom-5 right-5 z-50 rounded-xl px-4 py-3 text-xs font-semibold shadow-2xl ring-1 ${
              toast.tone === 'success'
                ? 'bg-emerald-950/90 text-emerald-200 ring-emerald-500/40'
                : toast.tone === 'error'
                ? 'bg-rose-950/90 text-rose-200 ring-rose-500/40'
                : 'bg-slate-900/95 text-cyan-200 ring-cyan-500/40'
            }`}
          >
            {toast.msg}
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
};

export default App;
