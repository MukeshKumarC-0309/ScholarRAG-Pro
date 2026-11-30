"""Dynamic cosmic glassmorphism CSS, sticky top pill-tabs, smooth transitions & interactive neural canvas."""

from __future__ import annotations

import streamlit as st
import streamlit.components.v1 as components


CUSTOM_CSS = """
<style>
    @import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=Plus+Jakarta+Sans:wght@600;700;800&display=swap');

    html, body, [class*="css"] {
        font-family: 'Inter', system-ui, -apple-system, sans-serif;
        scroll-behavior: smooth;
    }
    h1, h2, h3, h4 {
        font-family: 'Plus Jakarta Sans', 'Inter', sans-serif !important;
    }

    /* Smooth Keyframe Animations */
    @keyframes tabReveal {
        0% { opacity: 0; transform: translateY(12px); }
        100% { opacity: 1; transform: translateY(0); }
    }
    @keyframes cardFlipIn {
        0% { opacity: 0.2; transform: rotateX(-16deg) scale(0.98); }
        100% { opacity: 1; transform: rotateX(0deg) scale(1); }
    }
    @keyframes shimmerGlow {
        0%, 100% { box-shadow: 0 12px 36px rgba(14, 165, 233, 0.16); }
        50% { box-shadow: 0 16px 46px rgba(99, 102, 241, 0.26); }
    }

    /* Animated cosmic aurora background on Streamlit root */
    .stApp {
        background:
            radial-gradient(circle at 12% 14%, rgba(56, 189, 248, 0.16) 0%, transparent 42%),
            radial-gradient(circle at 86% 24%, rgba(99, 102, 241, 0.18) 0%, transparent 46%),
            radial-gradient(circle at 48% 88%, rgba(20, 184, 166, 0.13) 0%, transparent 44%),
            linear-gradient(180deg, #020617 0%, #070f24 55%, #020617 100%) !important;
        background-attachment: fixed !important;
    }

    /* Subtle architectural grid overlay */
    .stApp::before {
        content: "";
        position: fixed;
        inset: 0;
        pointer-events: none;
        background-image:
            linear-gradient(to right, rgba(148, 163, 184, 0.055) 1px, transparent 1px),
            linear-gradient(to bottom, rgba(148, 163, 184, 0.055) 1px, transparent 1px);
        background-size: 56px 56px;
        z-index: 0;
    }

    .block-container {
        position: relative;
        z-index: 1;
        padding-top: 1rem;
        padding-bottom: 2.5rem;
        max-width: 1340px;
    }

    /* Glass sidebar */
    section[data-testid="stSidebar"] {
        background: rgba(15, 23, 42, 0.84) !important;
        backdrop-filter: blur(18px);
        border-right: 1px solid rgba(148, 163, 184, 0.14);
    }

    /* Floating Sticky Top Pill-Tab Navigation Bar */
    div[data-baseweb="tab-list"] {
        position: sticky;
        top: 0.45rem;
        z-index: 99;
        background: rgba(15, 23, 42, 0.84) !important;
        backdrop-filter: blur(18px);
        -webkit-backdrop-filter: blur(18px);
        border: 1px solid rgba(148, 163, 184, 0.22);
        border-radius: 16px;
        padding: 0.38rem 0.45rem !important;
        gap: 0.35rem !important;
        margin-bottom: 1.25rem !important;
        box-shadow: 0 12px 32px rgba(2, 6, 23, 0.55);
    }
    button[data-baseweb="tab"] {
        font-weight: 600 !important;
        font-size: 0.88rem !important;
        padding: 0.55rem 1.05rem !important;
        border-radius: 11px !important;
        color: #94a3b8 !important;
        transition: all 0.24s cubic-bezier(0.4, 0, 0.2, 1) !important;
        border: 1px solid transparent !important;
    }
    button[data-baseweb="tab"]:hover {
        color: #f8fafc !important;
        background: rgba(56, 189, 248, 0.12) !important;
        transform: translateY(-1px);
    }
    button[data-baseweb="tab"][aria-selected="true"] {
        background: linear-gradient(135deg, rgba(14, 165, 233, 0.92), rgba(99, 102, 241, 0.92)) !important;
        color: #ffffff !important;
        border: 1px solid rgba(186, 230, 253, 0.35) !important;
        box-shadow: 0 6px 18px rgba(14, 165, 233, 0.32) !important;
    }
    div[data-baseweb="tab-highlight"] {
        display: none !important;
    }
    div[data-baseweb="tab-border"] {
        display: none !important;
    }

    /* Smooth animated reveal on every tab panel */
    div[data-baseweb="tab-panel"] {
        animation: tabReveal 0.34s cubic-bezier(0.22, 1, 0.36, 1) both;
    }

    /* Smooth button micro-interactions */
    .stButton > button, .stDownloadButton > button {
        border-radius: 11px !important;
        transition: transform 0.18s ease, box-shadow 0.2s ease, border-color 0.2s ease !important;
    }
    .stButton > button:hover, .stDownloadButton > button:hover {
        transform: translateY(-1px);
        box-shadow: 0 8px 20px rgba(14, 165, 233, 0.18);
    }

    /* Compact Glass Hero Banner */
    .hero-banner {
        background: linear-gradient(135deg, rgba(15, 23, 42, 0.86) 0%, rgba(30, 58, 138, 0.56) 52%, rgba(8, 145, 178, 0.44) 100%);
        backdrop-filter: blur(18px);
        border: 1px solid rgba(56, 189, 248, 0.28);
        color: #f8fafc;
        padding: 1.2rem 1.75rem;
        border-radius: 18px;
        margin-bottom: 0.9rem;
        animation: shimmerGlow 8s ease-in-out infinite;
        display: flex;
        justify-content: space-between;
        align-items: center;
        flex-wrap: wrap;
        gap: 1rem;
    }
    .hero-banner h1 {
        margin: 0;
        font-size: 1.78rem;
        font-weight: 800;
        letter-spacing: -0.025em;
        background: linear-gradient(90deg, #ffffff 0%, #bae6fd 65%, #a5b4fc 100%);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
    }
    .hero-banner p {
        margin: 0.25rem 0 0 0;
        font-size: 0.9rem;
        color: #cbd5e1;
    }
    .hero-pill {
        background: rgba(56, 189, 248, 0.16);
        border: 1px solid rgba(56, 189, 248, 0.4);
        padding: 0.42rem 0.95rem;
        border-radius: 999px;
        font-size: 0.8rem;
        font-weight: 600;
        color: #e0f2fe;
        white-space: nowrap;
    }

    /* Compact 4-Step Workflow Stepper */
    .stepper-row {
        display: grid;
        grid-template-columns: repeat(4, 1fr);
        gap: 0.65rem;
        margin-bottom: 1rem;
    }
    .step-card {
        background: rgba(15, 23, 42, 0.66);
        backdrop-filter: blur(14px);
        border: 1px solid rgba(148, 163, 184, 0.16);
        border-radius: 12px;
        padding: 0.65rem 0.9rem;
        transition: transform 0.22s ease, border-color 0.22s ease, box-shadow 0.22s ease;
    }
    .step-card:hover {
        transform: translateY(-2px);
        border-color: rgba(56, 189, 248, 0.48);
        box-shadow: 0 10px 26px rgba(14, 165, 233, 0.15);
    }
    .step-card.done {
        border-color: rgba(34, 197, 94, 0.45);
        background: linear-gradient(145deg, rgba(15, 23, 42, 0.78), rgba(20, 83, 45, 0.26));
    }
    .step-num {
        font-size: 0.68rem;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.08em;
        color: #38bdf8;
    }
    .step-card.done .step-num {
        color: #4ade80;
    }
    .step-title {
        font-size: 0.88rem;
        font-weight: 700;
        color: #f8fafc;
        margin-top: 0.1rem;
    }
    .step-sub {
        font-size: 0.74rem;
        color: #94a3b8;
    }

    /* Glass KPI Cards */
    .kpi-card {
        background: linear-gradient(145deg, rgba(30, 41, 59, 0.68), rgba(15, 23, 42, 0.8));
        backdrop-filter: blur(14px);
        border: 1px solid rgba(148, 163, 184, 0.16);
        border-top: 3px solid #38bdf8;
        border-radius: 14px;
        padding: 0.95rem 1.15rem;
        margin-bottom: 0.7rem;
        transition: transform 0.22s ease, border-color 0.22s ease, box-shadow 0.22s ease;
    }
    .kpi-card:hover {
        transform: translateY(-3px);
        border-color: rgba(56, 189, 248, 0.5);
        box-shadow: 0 12px 28px rgba(14, 165, 233, 0.16);
    }
    .kpi-card.teal { border-top-color: #2dd4bf; }
    .kpi-card.purple { border-top-color: #a78bfa; }
    .kpi-card.amber { border-top-color: #fbbf24; }
    .kpi-card.green { border-top-color: #4ade80; }
    .kpi-label {
        font-size: 0.72rem;
        font-weight: 700;
        color: #94a3b8;
        text-transform: uppercase;
        letter-spacing: 0.06em;
    }
    .kpi-value {
        font-size: 1.7rem;
        font-weight: 800;
        color: #ffffff;
        margin-top: 0.18rem;
        line-height: 1.2;
    }
    .kpi-sub {
        font-size: 0.75rem;
        color: #94a3b8;
        margin-top: 0.18rem;
    }

    /* Interactive 3D Flashcard Box */
    .flashcard-box {
        background: linear-gradient(145deg, rgba(15, 23, 42, 0.88), rgba(30, 58, 138, 0.35));
        border: 1.5px solid rgba(56, 189, 248, 0.38);
        border-radius: 20px;
        padding: 2rem 2.2rem;
        margin: 1rem 0;
        min-height: 220px;
        display: flex;
        flex-direction: column;
        justify-content: center;
        box-shadow: 0 18px 42px rgba(2, 6, 23, 0.52);
        animation: cardFlipIn 0.34s cubic-bezier(0.22, 1, 0.36, 1) both;
    }
    .flashcard-box.flipped {
        background: linear-gradient(145deg, rgba(15, 23, 42, 0.9), rgba(20, 83, 45, 0.32));
        border-color: rgba(74, 222, 128, 0.45);
    }
    .flashcard-meta {
        margin-bottom: 0.85rem;
    }
    .flashcard-side-tag {
        font-size: 0.72rem;
        font-weight: 800;
        letter-spacing: 0.12em;
        color: #38bdf8;
        margin-bottom: 0.5rem;
    }
    .flashcard-box.flipped .flashcard-side-tag {
        color: #4ade80;
    }
    .flashcard-text {
        font-size: 1.15rem;
        line-height: 1.65;
        font-weight: 500;
        color: #f8fafc;
    }

    /* Pill Badges */
    .badge {
        display: inline-block;
        padding: 0.2rem 0.65rem;
        border-radius: 999px;
        font-size: 0.74rem;
        font-weight: 600;
        margin-right: 0.35rem;
        margin-bottom: 0.25rem;
    }
    .badge-blue { background: rgba(56, 189, 248, 0.18); color: #7dd3fc; border: 1px solid rgba(56, 189, 248, 0.32); }
    .badge-teal { background: rgba(45, 212, 191, 0.18); color: #5eead4; border: 1px solid rgba(45, 212, 191, 0.32); }
    .badge-amber { background: rgba(251, 191, 36, 0.18); color: #fcd34d; border: 1px solid rgba(251, 191, 36, 0.32); }
    .badge-red { background: rgba(248, 113, 113, 0.18); color: #fca5a5; border: 1px solid rgba(248, 113, 113, 0.32); }
    .badge-green { background: rgba(74, 222, 128, 0.18); color: #86efac; border: 1px solid rgba(74, 222, 128, 0.32); }
    .badge-purple { background: rgba(167, 139, 250, 0.18); color: #c4b5fd; border: 1px solid rgba(167, 139, 250, 0.32); }
    .badge-slate { background: rgba(148, 163, 184, 0.16); color: #cbd5e1; border: 1px solid rgba(148, 163, 184, 0.25); }

    /* Content cards */
    .citation-card {
        background: rgba(15, 23, 42, 0.86);
        border: 1px solid rgba(56, 189, 248, 0.25);
        border-left: 4px solid #38bdf8;
        border-radius: 12px;
        padding: 0.8rem 1rem;
        margin-bottom: 0.65rem;
        font-size: 0.88rem;
        color: #e2e8f0;
        transition: border-color 0.2s ease, transform 0.2s ease;
    }
    .citation-card:hover {
        border-color: rgba(56, 189, 248, 0.55);
        transform: translateX(3px);
    }
    .exam-sheet-header {
        background: rgba(15, 23, 42, 0.88);
        border: 1.5px solid rgba(56, 189, 248, 0.35);
        border-radius: 14px;
        padding: 1.25rem 1.5rem;
        text-align: center;
        margin-bottom: 1rem;
        box-shadow: 0 10px 30px rgba(2, 6, 23, 0.45);
    }
    .exam-sheet-header h2 {
        margin: 0;
        font-size: 1.25rem;
        color: #ffffff;
        letter-spacing: 0.04em;
        text-transform: uppercase;
    }
    .exam-sheet-header p {
        margin: 0.3rem 0 0 0;
        color: #cbd5e1;
        font-size: 0.92rem;
    }
    .question-card {
        background: rgba(15, 23, 42, 0.72);
        border: 1px solid rgba(148, 163, 184, 0.18);
        border-left: 4px solid #38bdf8;
        border-radius: 12px;
        padding: 1rem 1.15rem;
        margin-bottom: 0.8rem;
        color: #f1f5f9;
        transition: border-color 0.2s ease, transform 0.2s ease;
    }
    .question-card:hover {
        border-color: rgba(56, 189, 248, 0.52);
        transform: translateY(-2px);
    }
    .or-divider {
        text-align: center;
        font-weight: 800;
        color: #fbbf24;
        margin: 0.5rem 0;
        letter-spacing: 0.16em;
        font-size: 0.78rem;
    }
    .empty-state-box {
        background: linear-gradient(135deg, rgba(15, 23, 42, 0.82), rgba(30, 58, 138, 0.3));
        border: 1.5px dashed rgba(56, 189, 248, 0.4);
        border-radius: 16px;
        padding: 1.75rem 2rem;
        text-align: center;
        margin: 0.75rem 0 1.25rem 0;
    }
    .empty-state-box h3 {
        margin: 0 0 0.4rem 0;
        color: #ffffff;
    }
    .empty-state-box p {
        margin: 0;
        color: #cbd5e1;
        font-size: 0.94rem;
    }

    @media (max-width: 900px) {
        .stepper-row {
            grid-template-columns: repeat(2, 1fr);
        }
    }
</style>
"""


NEURAL_CANVAS_SCRIPT = """
<script>
(function() {
  const doc = window.parent.document;
  if (doc.getElementById('scholar-neural-bg')) return;
  const canvas = doc.createElement('canvas');
  canvas.id = 'scholar-neural-bg';
  Object.assign(canvas.style, {
    position: 'fixed',
    top: '0',
    left: '0',
    width: '100vw',
    height: '100vh',
    pointerEvents: 'none',
    zIndex: '0',
    opacity: '0.68'
  });
  doc.body.prepend(canvas);
  const ctx = canvas.getContext('2d');
  let w = canvas.width = window.parent.innerWidth;
  let h = canvas.height = window.parent.innerHeight;
  const mouse = { x: -9999, y: -9999 };
  const pts = Array.from({ length: 50 }, () => ({
    x: Math.random() * w,
    y: Math.random() * h,
    vx: (Math.random() - 0.5) * 0.42,
    vy: (Math.random() - 0.5) * 0.42,
    r: Math.random() * 1.6 + 1.0,
    hue: Math.random() > 0.5 ? 195 : 255
  }));
  window.parent.addEventListener('resize', () => {
    w = canvas.width = window.parent.innerWidth;
    h = canvas.height = window.parent.innerHeight;
  });
  window.parent.addEventListener('mousemove', (e) => {
    mouse.x = e.clientX;
    mouse.y = e.clientY;
  });
  function tick() {
    ctx.clearRect(0, 0, w, h);
    for (let i = 0; i < pts.length; i++) {
      const p = pts[i];
      p.x += p.vx; p.y += p.vy;
      if (p.x < 0 || p.x > w) p.vx *= -1;
      if (p.y < 0 || p.y > h) p.vy *= -1;
      const dm = Math.hypot(mouse.x - p.x, mouse.y - p.y);
      if (dm < 165 && dm > 1) {
        p.x += ((mouse.x - p.x) / dm) * 0.3;
        p.y += ((mouse.y - p.y) / dm) * 0.3;
      }
      ctx.beginPath();
      ctx.arc(p.x, p.y, p.r, 0, Math.PI * 2);
      ctx.fillStyle = `hsla(${p.hue}, 90%, 70%, 0.55)`;
      ctx.fill();
      for (let j = i + 1; j < pts.length; j++) {
        const q = pts[j];
        const d = Math.hypot(p.x - q.x, p.y - q.y);
        if (d < 130) {
          ctx.beginPath();
          ctx.moveTo(p.x, p.y);
          ctx.lineTo(q.x, q.y);
          ctx.strokeStyle = `rgba(56, 189, 248, ${(1 - d / 130) * 0.16})`;
          ctx.lineWidth = 0.9;
          ctx.stroke();
        }
      }
      if (dm < 165) {
        ctx.beginPath();
        ctx.moveTo(p.x, p.y);
        ctx.lineTo(mouse.x, mouse.y);
        ctx.strokeStyle = `rgba(129, 140, 248, ${(1 - dm / 165) * 0.26})`;
        ctx.lineWidth = 1.0;
        ctx.stroke();
      }
    }
    window.parent.requestAnimationFrame(tick);
  }
  tick();
})();
</script>
"""


def inject_styles() -> None:
    st.markdown(CUSTOM_CSS, unsafe_allow_html=True)
    components.html(NEURAL_CANVAS_SCRIPT, height=0, width=0)


def render_hero(title: str, subtitle: str, status_pill: str = "") -> None:
    pill_html = f'<div class="hero-pill">{status_pill}</div>' if status_pill else ""
    st.markdown(
        f"""
        <div class="hero-banner">
            <div>
                <h1>{title}</h1>
                <p>{subtitle}</p>
            </div>
            {pill_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_workflow_stepper(
    has_docs: bool,
    has_chat: bool,
    has_paper: bool,
    has_quiz: bool,
) -> None:
    steps = [
        ("Step 1 - Knowledge Base", "Upload PDFs or Demo Pack", "Indexed & Ready" if has_docs else "Start here", has_docs),
        ("Step 2 - RAG Tutor", "Ask Cited Questions", "Session Active" if has_chat else "Grounded Q&A", has_chat),
        ("Step 3 - Exam Studio", "Midsem / Endsem / PYQ", "Paper Ready" if has_paper else "PDF + Answer Key", has_paper),
        ("Step 4 - Quiz & Mastery", "MCQs & Revision Coach", "Analytics Active" if has_quiz else "Weak-Topic Coach", has_quiz),
    ]
    cards = []
    for num, title, sub, done in steps:
        cls = "step-card done" if done else "step-card"
        prefix = "[Done] " if done else ""
        cards.append(
            f'<div class="{cls}">'
            f'<div class="step-num">{prefix}{num}</div>'
            f'<div class="step-title">{title}</div>'
            f'<div class="step-sub">{sub}</div>'
            f"</div>"
        )
    st.markdown(f'<div class="stepper-row">{"".join(cards)}</div>', unsafe_allow_html=True)


def render_kpi_card(label: str, value: str | int, sub: str = "", accent: str = "blue") -> None:
    cls = f"kpi-card {accent}" if accent != "blue" else "kpi-card"
    sub_html = f'<div class="kpi-sub">{sub}</div>' if sub else ""
    st.markdown(
        f"""
        <div class="{cls}">
            <div class="kpi-label">{label}</div>
            <div class="kpi-value">{value}</div>
            {sub_html}
        </div>
        """,
        unsafe_allow_html=True,
    )


def difficulty_badge(level: str) -> str:
    cls = {
        "Easy": "badge-green",
        "Medium": "badge-amber",
        "Hard": "badge-red",
    }.get(level, "badge-slate")
    return f'<span class="badge {cls}">{level}</span>'


def status_badge(status: str) -> str:
    cls = {
        "Critical": "badge-red",
        "Needs Practice": "badge-amber",
        "Proficient": "badge-blue",
        "Mastered": "badge-green",
    }.get(status, "badge-slate")
    return f'<span class="badge {cls}">{status}</span>'


def confidence_badge(confidence: float) -> str:
    pct = int(confidence * 100)
    if pct >= 70:
        cls, label = "badge-green", f"High Grounding ({pct}%)"
    elif pct >= 45:
        cls, label = "badge-amber", f"Moderate Grounding ({pct}%)"
    else:
        cls, label = "badge-red", f"Low Grounding ({pct}%)"
    return f'<span class="badge {cls}">{label}</span>'
