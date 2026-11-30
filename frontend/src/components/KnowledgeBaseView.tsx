import React, { useRef, useState } from 'react';
import { motion } from 'framer-motion';
import {
  BookOpen,
  FileText,
  Layers,
  Loader2,
  Package,
  Search,
  Sparkles,
  Trash2,
  UploadCloud,
} from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { api } from '../api';
import type { DocumentsResponse } from '../types';

interface Props {
  data: DocumentsResponse | null;
  onRefresh: () => Promise<void>;
  onNotify: (msg: string, tone?: 'info' | 'success' | 'error') => void;
}

export const KnowledgeBaseView: React.FC<Props> = ({ data, onRefresh, onNotify }) => {
  const [docType, setDocType] = useState<'study_material' | 'pyq' | 'syllabus'>('study_material');
  const [dragActive, setDragActive] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [loadingDemo, setLoadingDemo] = useState(false);
  const [chunkSearch, setChunkSearch] = useState('');
  const [showChunks, setShowChunks] = useState(false);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const handleFiles = async (fileList: FileList | null) => {
    if (!fileList || fileList.length === 0) return;
    setUploading(true);
    try {
      const res = await api.uploadDocuments(Array.from(fileList), docType);
      onNotify(
        `Indexed ${res.indexed_count} file(s) (${res.chunks_added} searchable chunks)` +
          (res.skipped.length ? `. Skipped duplicates: ${res.skipped.join(', ')}` : ''),
        'success'
      );
      await onRefresh();
    } catch (e: unknown) {
      onNotify(e instanceof Error ? e.message : 'Upload failed', 'error');
    } finally {
      setUploading(false);
      if (fileInputRef.current) fileInputRef.current.value = '';
    }
  };

  const handleDemoLoad = async () => {
    setLoadingDemo(true);
    try {
      const res = await api.loadDemoPack();
      if (res.indexed_count > 0) {
        onNotify(
          `Loaded ${res.indexed_count} university demo PDFs (${res.chunks_added} chunks indexed)`,
          'success'
        );
      } else {
        onNotify('Demo Course Pack is already indexed in your Knowledge Base.', 'info');
      }
      await onRefresh();
    } catch (e: unknown) {
      onNotify(e instanceof Error ? e.message : 'Failed to load demo pack', 'error');
    } finally {
      setLoadingDemo(false);
    }
  };

  const handleDelete = async (docId: string, name: string) => {
    try {
      await api.deleteDocument(docId);
      onNotify(`Removed ${name}`, 'info');
      await onRefresh();
    } catch (e: unknown) {
      onNotify(e instanceof Error ? e.message : 'Delete failed', 'error');
    }
  };

  const handleClearAll = async () => {
    try {
      await api.clearDocuments();
      onNotify('Knowledge Base cleared', 'info');
      await onRefresh();
    } catch (e: unknown) {
      onNotify(e instanceof Error ? e.message : 'Clear failed', 'error');
    }
  };

  const stats = data?.stats;
  const docs = data?.documents || [];
  const docChartData = docs.map((d) => ({
    name: d.doc_name.replace(/\.pdf$/i, '').slice(0, 22),
    chunks: d.total_chunks,
    pages: d.total_pages,
  }));

  const filteredChunks = (data?.chunks_preview || []).filter(
    (c) =>
      !chunkSearch.trim() ||
      c.text.toLowerCase().includes(chunkSearch.toLowerCase()) ||
      c.doc_name.toLowerCase().includes(chunkSearch.toLowerCase()) ||
      c.section_heading.toLowerCase().includes(chunkSearch.toLowerCase())
  );

  return (
    <div className="space-y-6">
      {/* Top Upload & Demo Pack Grid */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        {/* Interactive Drag & Drop Upload Zone */}
        <div className="glass-panel rounded-2xl p-6 lg:col-span-2">
          <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="text-lg font-bold text-white">Multi-PDF Ingestion Engine</h2>
              <p className="text-sm text-slate-400">
                PyMuPDF extraction with page provenance, heading detection & overlapping chunking.
              </p>
            </div>
            <div className="flex rounded-xl bg-slate-900/80 p-1 ring-1 ring-slate-700/60">
              {(
                [
                  ['study_material', 'Study Material'],
                  ['pyq', 'PYQ Paper'],
                  ['syllabus', 'Syllabus'],
                ] as const
              ).map(([val, label]) => (
                <button
                  key={val}
                  onClick={() => setDocType(val)}
                  className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition-all ${
                    docType === val
                      ? 'bg-gradient-to-r from-cyan-500 to-blue-600 text-white shadow-md'
                      : 'text-slate-400 hover:text-slate-200'
                  }`}
                >
                  {label}
                </button>
              ))}
            </div>
          </div>

          <div
            onDragOver={(e) => {
              e.preventDefault();
              setDragActive(true);
            }}
            onDragLeave={() => setDragActive(false)}
            onDrop={(e) => {
              e.preventDefault();
              setDragActive(false);
              handleFiles(e.dataTransfer.files);
            }}
            onClick={() => fileInputRef.current?.click()}
            className={`group flex cursor-pointer flex-col items-center justify-center rounded-2xl border-2 border-dashed px-6 py-10 text-center transition-all ${
              dragActive
                ? 'border-cyan-400 bg-cyan-500/10 scale-[1.01]'
                : 'border-slate-700/80 bg-slate-900/40 hover:border-cyan-500/60 hover:bg-slate-900/70'
            }`}
          >
            <input
              ref={fileInputRef}
              type="file"
              multiple
              accept=".pdf,.txt,.md"
              className="hidden"
              onChange={(e) => handleFiles(e.target.files)}
            />
            <div className="mb-3 flex h-14 w-14 items-center justify-center rounded-2xl bg-gradient-to-br from-cyan-500/20 to-indigo-500/20 text-cyan-400 ring-1 ring-cyan-500/30 transition-transform group-hover:scale-110">
              {uploading ? <Loader2 className="h-7 w-7 animate-spin" /> : <UploadCloud className="h-7 w-7" />}
            </div>
            <p className="text-base font-semibold text-slate-100">
              {uploading ? 'Extracting, chunking & embedding documents...' : 'Drop PDF, TXT, or MD files here'}
            </p>
            <p className="mt-1 text-xs text-slate-400">
              or click to browse • Multiple files supported • Automatic SHA-256 deduplication
            </p>
          </div>
        </div>

        {/* Quick Start Demo Course Pack */}
        <div className="glass-panel flex flex-col justify-between rounded-2xl p-6">
          <div>
            <div className="mb-3 inline-flex items-center gap-2 rounded-full bg-indigo-500/15 px-3 py-1 text-xs font-semibold text-indigo-300 ring-1 ring-indigo-500/30">
              <Sparkles className="h-3.5 w-3.5" /> Instant Sandbox
            </div>
            <h3 className="text-lg font-bold text-white">Demo Course Pack</h3>
            <p className="mt-2 text-sm leading-relaxed text-slate-400">
              Load 4 realistic university PDFs (<span className="text-slate-200">DSA, Operating Systems, DBMS</span>,
              and <span className="text-slate-200">CS301 Endsem PYQ 2025</span>) to test every feature in seconds.
            </p>
          </div>

          <div className="mt-6 space-y-2.5">
            <button
              onClick={handleDemoLoad}
              disabled={loadingDemo}
              className="flex w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-cyan-500 via-blue-600 to-indigo-600 px-4 py-3 text-sm font-semibold text-white shadow-lg shadow-cyan-500/20 transition-all hover:brightness-110 active:scale-[0.98] disabled:opacity-60"
            >
              {loadingDemo ? <Loader2 className="h-4 w-4 animate-spin" /> : <Package className="h-4 w-4" />}
              {loadingDemo ? 'Indexing Demo PDFs...' : 'Load Demo Course Pack'}
            </button>

            {docs.length > 0 && (
              <button
                onClick={handleClearAll}
                className="flex w-full items-center justify-center gap-2 rounded-xl border border-rose-500/30 bg-rose-500/10 px-4 py-2.5 text-xs font-semibold text-rose-300 transition-colors hover:bg-rose-500/20"
              >
                <Trash2 className="h-3.5 w-3.5" /> Clear Knowledge Base
              </button>
            )}
          </div>
        </div>
      </div>

      {/* KPI Row */}
      {stats && stats.total_documents > 0 && (
        <>
          <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
            {[
              { label: 'Indexed Documents', value: stats.total_documents, sub: 'Active in NumPy store', icon: BookOpen, color: 'text-cyan-400' },
              { label: 'Total Pages', value: stats.total_pages, sub: `${stats.total_words.toLocaleString()} words extracted`, icon: FileText, color: 'text-teal-400' },
              { label: 'Vector Chunks', value: stats.total_chunks, sub: 'Dense Cosine + BM25', icon: Layers, color: 'text-indigo-400' },
              { label: 'PYQ Papers', value: stats.pyq_count, sub: 'Exam pattern intelligence', icon: Sparkles, color: 'text-amber-400' },
            ].map((item, idx) => (
              <motion.div
                key={item.label}
                initial={{ opacity: 0, y: 12 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: idx * 0.06 }}
                className="glass-card rounded-2xl p-5"
              >
                <div className="flex items-center justify-between">
                  <span className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                    {item.label}
                  </span>
                  <item.icon className={`h-4 w-4 ${item.color}`} />
                </div>
                <div className="mt-2 text-3xl font-extrabold text-white">{item.value}</div>
                <div className="mt-1 text-xs text-slate-400">{item.sub}</div>
              </motion.div>
            ))}
          </div>

          {/* Interactive Corpus Charts */}
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <div className="glass-panel rounded-2xl p-5">
              <h3 className="mb-4 text-sm font-bold uppercase tracking-wider text-slate-300">
                Indexed Chunks by Document
              </h3>
              <div className="h-60">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={docChartData} layout="vertical" margin={{ left: 10, right: 20 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.12)" />
                    <XAxis type="number" stroke="#94a3b8" fontSize={12} />
                    <YAxis type="category" dataKey="name" width={130} stroke="#cbd5e1" fontSize={11} />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: '#0f172a',
                        borderColor: '#334155',
                        borderRadius: '12px',
                        color: '#f8fafc',
                      }}
                    />
                    <Bar dataKey="chunks" fill="#38bdf8" radius={[0, 8, 8, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>

            <div className="glass-panel rounded-2xl p-5">
              <h3 className="mb-4 text-sm font-bold uppercase tracking-wider text-slate-300">
                Auto-Detected Course Topics
              </h3>
              <div className="h-60">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={data?.top_topics.slice(0, 8) || []} layout="vertical" margin={{ left: 10, right: 20 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="rgba(148,163,184,0.12)" />
                    <XAxis type="number" stroke="#94a3b8" fontSize={12} />
                    <YAxis type="category" dataKey="topic" width={130} stroke="#cbd5e1" fontSize={11} />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: '#0f172a',
                        borderColor: '#334155',
                        borderRadius: '12px',
                        color: '#f8fafc',
                      }}
                    />
                    <Bar dataKey="count" fill="#818cf8" radius={[0, 8, 8, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          </div>

          {/* Document Cards */}
          <div>
            <div className="mb-3 flex items-center justify-between">
              <h3 className="text-base font-bold text-white">Indexed Document Library</h3>
              <button
                onClick={() => setShowChunks((v) => !v)}
                className="rounded-lg border border-slate-700 bg-slate-900/70 px-3 py-1.5 text-xs font-semibold text-cyan-300 hover:border-cyan-500/50"
              >
                {showChunks ? 'Hide Chunk Inspector' : 'Inspect Chunks & Provenance'}
              </button>
            </div>
            <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
              {docs.map((doc) => (
                <motion.div
                  key={doc.doc_id}
                  layout
                  initial={{ opacity: 0, scale: 0.98 }}
                  animate={{ opacity: 1, scale: 1 }}
                  className="glass-card rounded-2xl p-5"
                >
                  <div className="flex items-start justify-between gap-3">
                    <div>
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-semibold text-white">{doc.doc_name}</span>
                        <span
                          className={`rounded-full px-2.5 py-0.5 text-[11px] font-semibold ${
                            doc.doc_type === 'pyq'
                              ? 'bg-purple-500/20 text-purple-300 ring-1 ring-purple-500/30'
                              : doc.doc_type === 'syllabus'
                              ? 'bg-teal-500/20 text-teal-300 ring-1 ring-teal-500/30'
                              : 'bg-cyan-500/20 text-cyan-300 ring-1 ring-cyan-500/30'
                          }`}
                        >
                          {doc.doc_type.replace('_', ' ').toUpperCase()}
                        </span>
                      </div>
                      <p className="mt-1 text-xs text-slate-400">
                        {doc.total_pages} pages • {doc.total_chunks} chunks • {doc.total_words.toLocaleString()} words
                      </p>
                    </div>
                    <button
                      onClick={() => handleDelete(doc.doc_id, doc.doc_name)}
                      className="rounded-lg p-2 text-slate-400 transition-colors hover:bg-rose-500/15 hover:text-rose-400"
                      title="Remove document"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>

                  {doc.topics.length > 0 && (
                    <div className="mt-3 flex flex-wrap gap-1.5">
                      {doc.topics.slice(0, 6).map((t) => (
                        <span
                          key={t}
                          className="rounded-md bg-slate-800/90 px-2 py-0.5 text-[11px] font-medium text-slate-300 ring-1 ring-slate-700/70"
                        >
                          {t}
                        </span>
                      ))}
                    </div>
                  )}
                </motion.div>
              ))}
            </div>
          </div>

          {/* Interactive Chunk Inspector */}
          {showChunks && (
            <div className="glass-panel rounded-2xl p-5">
              <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
                <h3 className="text-sm font-bold text-white">Chunk & Page Provenance Inspector</h3>
                <div className="relative w-full max-w-xs">
                  <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
                  <input
                    value={chunkSearch}
                    onChange={(e) => setChunkSearch(e.target.value)}
                    placeholder="Filter chunks by keyword or doc..."
                    className="w-full rounded-xl border border-slate-700 bg-slate-900/80 py-2 pl-9 pr-3 text-xs text-slate-100 placeholder-slate-500 focus:border-cyan-500 focus:outline-none"
                  />
                </div>
              </div>
              <div className="max-h-96 space-y-3 overflow-y-auto pr-1">
                {filteredChunks.slice(0, 20).map((c) => (
                  <div
                    key={c.chunk_id}
                    className="rounded-xl border border-slate-800 bg-slate-900/60 p-3.5 text-xs"
                  >
                    <div className="mb-1.5 flex flex-wrap items-center justify-between gap-2">
                      <span className="font-semibold text-cyan-300">
                        [{c.doc_name}, p. {c.page_number}] — {c.section_heading || 'General'}
                      </span>
                      <span className="text-slate-500">{c.word_count} words</span>
                    </div>
                    <p className="leading-relaxed text-slate-300">{c.text}</p>
                  </div>
                ))}
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
};
