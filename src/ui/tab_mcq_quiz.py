"""Module 5D / Step 4A: Interactive MCQ Quiz UI."""

from __future__ import annotations

import time
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src.analytics_engine import AnalyticsEngine
from src.llm_client import GeminiLLMClient
from src.mcq_engine import MCQGenerator, MCQQuiz, QuizEvaluation
from src.ui.styles import difficulty_badge, render_kpi_card
from src.vector_store import NumpyVectorStore


OPTION_LABELS = ["A", "B", "C", "D"]


def render_mcq_quiz_tab(
    vector_store: NumpyVectorStore,
    llm_client: GeminiLLMClient,
    analytics_engine: AnalyticsEngine,
) -> None:
    st.subheader("Interactive MCQ Quiz & Adaptive Practice")
    st.caption(
        "Generate grounded quizzes from your uploaded PDFs or target your weak topics directly. "
        "Every attempt is automatically logged to the Performance Dashboard."
    )

    if vector_store.total_chunks == 0:
        st.warning(
            "No documents indexed yet. Click Load Demo Course Pack at the top or upload PDFs in Knowledge Base."
        )
        return

    prefill_topics: list[str] = st.session_state.pop("remedial_topics", [])
    weak_topics = [w.topic for w in analytics_engine.get_weak_topics()]
    all_topics = list(dict.fromkeys(weak_topics + vector_store.get_all_topics()))
    all_docs = [d.doc_name for d in vector_store.documents.values() if d.doc_type != "pyq"] or [
        d.doc_name for d in vector_store.documents.values()
    ]

    with st.container(border=True):
        st.markdown("### Configure Quiz")
        c1, c2, c3, c4 = st.columns([1.0, 1.1, 1.2, 1.4])
        num_q = c1.slider("Questions", min_value=3, max_value=20, value=6)
        difficulty = c2.selectbox("Difficulty", options=["Mixed", "Easy", "Medium", "Hard"], index=0)
        style = c3.selectbox(
            "Question Style",
            options=["Mixed", "Conceptual", "Application", "Scenario / Numerical"],
            index=0,
        )
        selected_docs = c4.multiselect("Source Docs (empty = all)", options=all_docs, default=[])

        focus_topics = st.multiselect(
            "Focus Topics (optional - select weak topics for targeted practice)",
            options=all_topics,
            default=[t for t in prefill_topics if t in all_topics],
        )

        b1, b2 = st.columns([2, 1])
        gen_clicked = b1.button("Generate New Quiz", type="primary", width="stretch")
        weak_clicked = b2.button(
            "Target My Weak Topics",
            disabled=not bool(weak_topics),
            width="stretch",
            help="Automatically focus on topics with <75% mastery.",
        )

        if gen_clicked or weak_clicked:
            target_topics = weak_topics[:5] if weak_clicked else focus_topics
            quiz_title = (
                "Targeted Weak-Topic Remedial Quiz"
                if weak_clicked
                else (f"Practice Quiz: {', '.join(target_topics[:2])}" if target_topics else "Full-Syllabus Practice Quiz")
            )
            generator = MCQGenerator(vector_store=vector_store, llm_client=llm_client)
            with st.spinner("Generating grounded MCQs with hints & explanations..."):
                try:
                    quiz = generator.generate_quiz(
                        num_questions=num_q,
                        difficulty=difficulty,  # type: ignore[arg-type]
                        style=style,  # type: ignore[arg-type]
                        selected_docs=selected_docs or None,
                        focus_topics=target_topics,
                        title=quiz_title,
                    )
                    st.session_state["active_quiz"] = quiz
                    st.session_state["quiz_answers"] = {}
                    st.session_state["quiz_start_time"] = time.time()
                    st.session_state["quiz_evaluation"] = None
                    st.rerun()
                except Exception as exc:
                    st.error(f"Quiz generation failed: {exc}")

    quiz: MCQQuiz | None = st.session_state.get("active_quiz")
    if quiz is None:
        return

    st.divider()
    if quiz.used_fallback:
        st.info(
            "Running in Offline Demo MCQ Mode (no GEMINI_API_KEY). "
            "Paste your Gemini API key in the sidebar for Gemini 4 crafted conceptual & numerical MCQs."
        )

    evaluation: QuizEvaluation | None = st.session_state.get("quiz_evaluation")

    if evaluation is None:
        st.markdown(f"### {quiz.title} ({quiz.quiz_id})")
        answers: dict[str, int | None] = st.session_state.setdefault("quiz_answers", {})
        answered_cnt = sum(1 for q in quiz.questions if answers.get(q.id) is not None)
        st.progress(answered_cnt / max(1, len(quiz.questions)), text=f"Answered {answered_cnt} of {len(quiz.questions)}")

        for idx, q in enumerate(quiz.questions, start=1):
            with st.container(border=True):
                st.markdown(
                    f"**Q{idx}. {q.question}**  \n"
                    f"{difficulty_badge(q.difficulty)}"
                    f'<span class="badge badge-blue">{q.topic}</span>'
                    f'<span class="badge badge-slate">{q.bloom_level}</span>',
                    unsafe_allow_html=True,
                )
                labeled_options = [f"{OPTION_LABELS[i]}. {opt}" for i, opt in enumerate(q.options)]
                prev_idx = answers.get(q.id)
                choice = st.radio(
                    f"Select answer for Q{idx}",
                    options=list(range(4)),
                    format_func=lambda i, opts=labeled_options: opts[i],
                    index=prev_idx,
                    key=f"radio_{quiz.quiz_id}_{q.id}",
                    label_visibility="collapsed",
                )
                answers[q.id] = choice
                if q.hint:
                    with st.expander("Need a hint?"):
                        st.caption(q.hint)

        if st.button("Submit Quiz & Analyze Performance", type="primary", width="stretch"):
            elapsed = time.time() - st.session_state.get("quiz_start_time", time.time())
            eval_result = MCQGenerator.evaluate_quiz(quiz, answers, duration_seconds=elapsed)
            analytics_engine.record_evaluation(eval_result)
            st.session_state["quiz_evaluation"] = eval_result
            st.rerun()

    else:
        st.markdown(f"### Quiz Results - {evaluation.title}")
        weak_in_quiz = [t for t, s in evaluation.topic_scores.items() if s["accuracy"] < 75.0]

        m1, m2, m3, m4 = st.columns(4)
        with m1:
            render_kpi_card("Final Score", f"{evaluation.score_pct}%", "Graded & logged", "green" if evaluation.score_pct >= 75 else "amber")
        with m2:
            render_kpi_card("Correct Answers", f"{evaluation.correct_count} / {evaluation.total_questions}", "Accuracy breakdown", "blue")
        with m3:
            render_kpi_card("Time Taken", f"{int(evaluation.duration_seconds)}s", "Session duration", "teal")
        with m4:
            render_kpi_card("Topics to Revise", len(weak_in_quiz), "Below 75% mastery", "amber" if weak_in_quiz else "green")

        g1, g2 = st.columns([1.0, 1.35])
        with g1:
            fig_gauge = go.Figure(
                go.Indicator(
                    mode="gauge+number",
                    value=evaluation.score_pct,
                    number={"suffix": "%"},
                    title={"text": "Quiz Score"},
                    gauge={
                        "axis": {"range": [0, 100]},
                        "bar": {"color": "#38bdf8"},
                        "steps": [
                            {"range": [0, 50], "color": "rgba(248, 113, 113, 0.25)"},
                            {"range": [50, 75], "color": "rgba(251, 191, 36, 0.25)"},
                            {"range": [75, 100], "color": "rgba(74, 222, 128, 0.25)"},
                        ],
                    },
                )
            )
            fig_gauge.update_layout(
                height=250,
                margin=dict(l=20, r=20, t=40, b=10),
                template="plotly_dark",
                paper_bgcolor="rgba(0,0,0,0)",
            )
            st.plotly_chart(fig_gauge, width="stretch")

        with g2:
            if evaluation.topic_scores:
                t_rows = [
                    {"Topic": t, "Accuracy (%)": s["accuracy"]}
                    for t, s in evaluation.topic_scores.items()
                ]
                fig_t = px.bar(
                    t_rows,
                    x="Accuracy (%)",
                    y="Topic",
                    orientation="h",
                    range_x=[0, 108],
                    text="Accuracy (%)",
                    title="Topic Accuracy in This Quiz",
                    template="plotly_dark",
                    color="Accuracy (%)",
                    color_continuous_scale=["#f87171", "#fbbf24", "#4ade80"],
                )
                fig_t.update_traces(texttemplate="%{text:.0f}%", textposition="outside")
                fig_t.update_layout(
                    height=250,
                    margin=dict(l=10, r=10, t=40, b=10),
                    coloraxis_showscale=False,
                    paper_bgcolor="rgba(0,0,0,0)",
                    plot_bgcolor="rgba(0,0,0,0)",
                )
                st.plotly_chart(fig_t, width="stretch")

        if weak_in_quiz:
            st.warning(
                f"Weak Topics Spotted: {', '.join(weak_in_quiz)} - "
                "Open the Performance Dashboard tab for your personalized revision roadmap."
            )
        else:
            st.success("Outstanding work! You scored >= 75% across every topic in this quiz.")

        st.markdown("#### Detailed Question-by-Question Review")
        q_lookup = {q.id: q for q in quiz.questions}
        for idx, outcome in enumerate(evaluation.outcomes, start=1):
            q_obj = q_lookup[outcome.question_id]
            tag = "[CORRECT]" if outcome.is_correct else "[WRONG]"
            with st.expander(
                f"{tag} Q{idx}: {outcome.question_text[:95]}... ({outcome.topic} | {outcome.difficulty})",
                expanded=not outcome.is_correct,
            ):
                user_str = (
                    f"{OPTION_LABELS[outcome.selected_index]}. {q_obj.options[outcome.selected_index]}"
                    if outcome.selected_index is not None
                    else "Not answered"
                )
                corr_str = f"{OPTION_LABELS[outcome.correct_index]}. {q_obj.options[outcome.correct_index]}"
                st.markdown(f"- **Your Answer:** {user_str}")
                st.markdown(f"- **Correct Answer:** **{corr_str}**")
                st.markdown(f"- **Explanation:** {outcome.explanation}")
                st.caption(f"Source Reference: [{outcome.source_doc}, p. {outcome.source_page}]")

        if st.button("Start Another Quiz", width="stretch"):
            st.session_state["active_quiz"] = None
            st.session_state["quiz_evaluation"] = None
            st.rerun()
