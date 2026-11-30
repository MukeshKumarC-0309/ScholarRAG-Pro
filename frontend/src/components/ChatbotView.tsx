import React, { useEffect, useRef, useState } from 'react';
import { motion } from 'framer-motion';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import {
  Bot,
  ChevronDown,
  ChevronUp,
  Download,
  FileText,
  Send,
  ShieldCheck,
  Sparkles,
  Trash2,
  User,
} from 'lucide-react';
import { api } from '../api';
import type { ChatMessage, DocumentsResponse } from '../types';

interface Props {
  docsData: DocumentsResponse | null;
  studyModes: string[];
  messages: ChatMessage[];
  setMessages: React.Dispatch<React.SetStateAction<ChatMessage[]>>;
  onGoToDocs: () => void;
}

const STARTER_PROMPTS = [
  'Explain AVL Tree rotations and compare them with Red-Black Trees.',
  "What are Coffman's 4 conditions for deadlock and how does Banker's Algorithm help?",
  'Distinguish between 3NF, BCNF, and Strict 2PL with examples.',
  'Summarize the Master Theorem cases and compare Merge Sort vs QuickSort.',
];

export const ChatbotView: React.FC<Props> = ({
  docsData,
  studyModes,
  messages,
  setMessages,
  onGoToDocs,
}) => {
  const [input, setInput] = useState('');
  const [mode, setMode] = useState(studyModes[0] || 'Balanced Academic');
  const [selectedDocs, setSelectedDocs] = useState<string[]>([]);
  const [isStreaming, setIsStreaming] = useState(false);
  const [expandedSources, setExpandedSources] = useState<Record<string, boolean>>({});
  const scrollRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: 'smooth' });
  }, [messages]);

  const docs = docsData?.documents || [];

  const sendMessage = async (promptText: string) => {
    const trimmed = promptText.trim();
    if (!trimmed || isStreaming) return;

    const userMsg: ChatMessage = {
      id: `u_${Date.now()}`,
      role: 'user',
      content: trimmed,
    };
    const assistantId = `a_${Date.now() + 1}`;
    const assistantPlaceholder: ChatMessage = {
      id: assistantId,
      role: 'assistant',
      content: '',
      streaming: true,
      mode,
    };

    const historyPayload = messages.slice(-8).map((m) => ({ role: m.role, content: m.content }));
    setMessages((prev) => [...prev, userMsg, assistantPlaceholder]);
    setInput('');
    setIsStreaming(true);

    try {
      await api.streamChat(
        {
          query: trimmed,
          mode,
          top_k: 6,
          doc_names: selectedDocs,
          history: historyPayload,
        },
        {
          onMeta: (meta) => {
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantId
                  ? { ...m, sources: meta.sources, confidence: meta.confidence, mode: meta.mode }
                  : m
              )
            );
          },
          onToken: (token) => {
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantId ? { ...m, content: m.content + token } : m
              )
            );
          },
          onError: (errMsg) => {
            setMessages((prev) =>
              prev.map((m) =>
                m.id === assistantId
                  ? { ...m, content: m.content + `\n\n> Error: ${errMsg}`, streaming: false }
                  : m
              )
            );
          },
          onDone: () => {
            setMessages((prev) =>
              prev.map((m) => (m.id === assistantId ? { ...m, streaming: false } : m))
            );
          },
        }
      );
    } catch (err: unknown) {
      const msg = err instanceof Error ? err.message : 'Streaming error';
      setMessages((prev) =>
        prev.map((m) =>
          m.id === assistantId ? { ...m, content: `Error: ${msg}`, streaming: false } : m
        )
      );
    } finally {
      setIsStreaming(false);
    }
  };

  const exportTranscript = () => {
    const md = messages
      .map((m) => `## ${m.role === 'user' ? 'Student' : 'ScholarRAG Tutor'}\n\n${m.content}`)
      .join('\n\n---\n\n');
    const blob = new Blob([md], { type: 'text/markdown' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'ScholarRAG_Study_Session.md';
    a.click();
    URL.revokeObjectURL(url);
  };

  if (docs.length === 0) {
    return (
      <div className="glass-panel flex flex-col items-center justify-center rounded-2xl px-6 py-16 text-center">
        <Bot className="mb-3 h-12 w-12 text-cyan-400" />
        <h3 className="text-xl font-bold text-white">Index Documents to Start Studying</h3>
        <p className="mt-2 max-w-md text-sm text-slate-400">
          Upload your PDFs or load the 1-click Demo Course Pack in the Knowledge Base to ask cited RAG questions.
        </p>
        <button
          onClick={onGoToDocs}
          className="mt-5 rounded-xl bg-gradient-to-r from-cyan-500 to-blue-600 px-5 py-2.5 text-sm font-semibold text-white shadow-lg shadow-cyan-500/20"
        >
          Go to Knowledge Base
        </button>
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-4">
      {/* Controls Bar */}
      <div className="glass-panel flex flex-wrap items-center justify-between gap-3 rounded-2xl p-4">
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-xs font-semibold uppercase tracking-wider text-slate-400">Mode:</span>
          {studyModes.map((m) => (
            <button
              key={m}
              onClick={() => setMode(m)}
              className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition-all ${
                mode === m
                  ? 'bg-gradient-to-r from-cyan-500 to-blue-600 text-white shadow'
                  : 'bg-slate-900/70 text-slate-300 ring-1 ring-slate-700/70 hover:text-white'
              }`}
            >
              {m}
            </button>
          ))}
        </div>

        <div className="flex items-center gap-2">
          {messages.length > 0 && (
            <>
              <button
                onClick={exportTranscript}
                className="flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-900/80 px-3 py-1.5 text-xs font-semibold text-slate-200 hover:border-cyan-500/50"
              >
                <Download className="h-3.5 w-3.5" /> Export
              </button>
              <button
                onClick={() => setMessages([])}
                className="flex items-center gap-1.5 rounded-lg border border-rose-500/30 bg-rose-500/10 px-3 py-1.5 text-xs font-semibold text-rose-300 hover:bg-rose-500/20"
              >
                <Trash2 className="h-3.5 w-3.5" /> Clear
              </button>
            </>
          )}
        </div>
      </div>

      {/* Document Scope Pills */}
      <div className="flex flex-wrap items-center gap-2 px-1">
        <span className="text-xs font-medium text-slate-400">Scope:</span>
        <button
          onClick={() => setSelectedDocs([])}
          className={`rounded-full px-3 py-1 text-xs font-semibold transition-colors ${
            selectedDocs.length === 0
              ? 'bg-cyan-500/20 text-cyan-300 ring-1 ring-cyan-500/40'
              : 'bg-slate-900/60 text-slate-400 hover:text-slate-200'
          }`}
        >
          All Documents ({docs.length})
        </button>
        {docs.map((d) => {
          const active = selectedDocs.includes(d.doc_name);
          return (
            <button
              key={d.doc_id}
              onClick={() =>
                setSelectedDocs((prev) =>
                  prev.includes(d.doc_name)
                    ? prev.filter((x) => x !== d.doc_name)
                    : [...prev, d.doc_name]
                )
              }
              className={`rounded-full px-3 py-1 text-xs font-medium transition-colors ${
                active
                  ? 'bg-indigo-500/25 text-indigo-200 ring-1 ring-indigo-400/50'
                  : 'bg-slate-900/60 text-slate-400 hover:text-slate-200'
              }`}
            >
              {d.doc_name.replace(/\.pdf$/i, '')}
            </button>
          );
        })}
      </div>

      {/* Chat Thread */}
      <div
        ref={scrollRef}
        className="glass-panel flex h-[520px] flex-col gap-4 overflow-y-auto rounded-2xl p-5"
      >
        {messages.length === 0 ? (
          <div className="my-auto flex flex-col items-center text-center">
            <div className="mb-3 flex h-14 w-14 items-center justify-center rounded-2xl bg-gradient-to-br from-cyan-500/20 to-indigo-500/25 text-cyan-300 ring-1 ring-cyan-400/30">
              <Sparkles className="h-7 w-7" />
            </div>
            <h3 className="text-lg font-bold text-white">Ask Your Grounded Academic Tutor</h3>
            <p className="mt-1 max-w-lg text-sm text-slate-400">
              Every answer is synthesized from your indexed PDFs with exact page citations and grounding scores.
            </p>
            <div className="mt-6 grid w-full max-w-3xl grid-cols-1 gap-3 sm:grid-cols-2">
              {STARTER_PROMPTS.map((q) => (
                <button
                  key={q}
                  onClick={() => sendMessage(q)}
                  className="glass-card rounded-xl p-3.5 text-left text-xs font-medium text-slate-200 hover:text-cyan-200"
                >
                  {q}
                </button>
              ))}
            </div>
          </div>
        ) : (
          messages.map((msg) => (
            <motion.div
              key={msg.id}
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              className={`flex gap-3 ${msg.role === 'user' ? 'justify-end' : 'justify-start'}`}
            >
              {msg.role === 'assistant' && (
                <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-cyan-500 to-indigo-600 text-white shadow">
                  <Bot className="h-5 w-5" />
                </div>
              )}

              <div
                className={`max-w-[82%] rounded-2xl px-4 py-3.5 ${
                  msg.role === 'user'
                    ? 'bg-gradient-to-r from-cyan-600 to-blue-600 text-white shadow-lg shadow-cyan-500/15'
                    : 'border border-slate-700/70 bg-slate-900/80 text-slate-100'
                }`}
              >
                <div className="md-content text-sm">
                  <ReactMarkdown remarkPlugins={[remarkGfm]}>{msg.content || '...'}</ReactMarkdown>
                  {msg.streaming && (
                    <span className="ml-1 inline-block h-4 w-1.5 animate-pulse bg-cyan-400 align-middle" />
                  )}
                </div>

                {/* Grounding & Sources Footer */}
                {msg.role === 'assistant' && msg.sources && msg.sources.length > 0 && (
                  <div className="mt-3 border-t border-slate-800 pt-2.5">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="inline-flex items-center gap-1 rounded-full bg-emerald-500/15 px-2.5 py-0.5 text-[11px] font-semibold text-emerald-300 ring-1 ring-emerald-500/30">
                          <ShieldCheck className="h-3 w-3" />
                          Grounding {Math.round((msg.confidence || 0) * 100)}%
                        </span>
                        <span className="rounded-full bg-slate-800 px-2.5 py-0.5 text-[11px] text-slate-300">
                          {msg.mode}
                        </span>
                      </div>
                      <button
                        onClick={() =>
                          setExpandedSources((prev) => ({ ...prev, [msg.id]: !prev[msg.id] }))
                        }
                        className="inline-flex items-center gap-1 text-xs font-semibold text-cyan-300 hover:text-cyan-200"
                      >
                        <FileText className="h-3.5 w-3.5" />
                        {msg.sources.length} Sources
                        {expandedSources[msg.id] ? (
                          <ChevronUp className="h-3.5 w-3.5" />
                        ) : (
                          <ChevronDown className="h-3.5 w-3.5" />
                        )}
                      </button>
                    </div>

                    {expandedSources[msg.id] && (
                      <div className="mt-3 space-y-2">
                        {msg.sources.map((src, idx) => (
                          <div
                            key={idx}
                            className="rounded-xl border border-cyan-500/20 bg-slate-950/70 p-3 text-xs"
                          >
                            <div className="flex flex-wrap items-center justify-between gap-2">
                              <span className="font-semibold text-cyan-300">
                                {src.citation} — {src.section}
                              </span>
                              <span className="rounded-full bg-cyan-500/15 px-2 py-0.5 text-[11px] font-semibold text-cyan-200">
                                Hybrid {src.score.toFixed(2)} (Sem {src.dense_score.toFixed(2)} | BM25{' '}
                                {src.lexical_score.toFixed(2)})
                              </span>
                            </div>
                            <p className="mt-1.5 leading-relaxed text-slate-400">{src.snippet}</p>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                )}
              </div>

              {msg.role === 'user' && (
                <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-slate-800 text-slate-200 ring-1 ring-slate-700">
                  <User className="h-5 w-5" />
                </div>
              )}
            </motion.div>
          ))
        )}
      </div>

      {/* Input Form */}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          sendMessage(input);
        }}
        className="glass-panel flex items-center gap-3 rounded-2xl p-2.5"
      >
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          disabled={isStreaming}
          placeholder="Ask any question from your uploaded PDFs, notes, or PYQs..."
          className="flex-1 bg-transparent px-3 py-2 text-sm text-white placeholder-slate-400 focus:outline-none"
        />
        <button
          type="submit"
          disabled={isStreaming || !input.trim()}
          className="flex items-center gap-2 rounded-xl bg-gradient-to-r from-cyan-500 to-blue-600 px-5 py-2.5 text-sm font-semibold text-white shadow-lg shadow-cyan-500/20 transition-all hover:brightness-110 disabled:opacity-50"
        >
          <Send className="h-4 w-4" />
          Send
        </button>
      </form>
    </div>
  );
};
