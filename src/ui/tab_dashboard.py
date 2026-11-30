"""Module 5E / Step 4B: Performance Analytics & Personalized Revision Dashboard UI."""

from __future__ import annotations

import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src.analytics_engine import AnalyticsEngine
from src.llm_client import GeminiLLMClient
from src.ui.styles import render_kpi_card, status_badge
from src.vector_store import NumpyVectorStore


def render_dashboard_tab(
    vector_store: NumpyVectorStore,
    llm_client: GeminiLLMClient,
    analytics_engine: AnalyticsEngine,
) -> None:
    st.subheader("Performance Dashboard & Personalized Revision Coach")

    kpis = analytics_engine.get_overview_kpis()
    if kpis["total_quizzes"] == 0:
        st.markdown(
            """
            <div class="empty-state-box">
                <h3>Your Learning Analytics Will Appear Here</h3>
                <p>Complete a quick quiz in the <strong>Interactive MCQ Quiz</strong> tab to unlock your Exam Readiness Gauge, Topic Mastery Matrix, Weak-Topic Alerts, and AI Personalized Revision Roadmap.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        return

    k1, k2, k3, k4 = st.columns(4)
    with k1:
        render_kpi_card("Quizzes Completed", kpis["total_quizzes"], "Logged sessions", "blue")
    with k2:
        render_kpi_card("Overall Accuracy", f"{kpis['overall_accuracy']}%", f"{kpis['total_correct']}/{kpis['total_questions']} correct", "teal")
    with k3:
        render_kpi_card("Average Score", f"{kpis['avg_score']}%", "Across all attempts", "purple")
    with k4:
        render_kpi_card("Personal Best", f"{kpis['best_score']}%", "Highest quiz score", "green")

    st.divider()

    c0, c1, c2 = st.columns([0.95, 1.3, 1.0])
    with c0:
        fig_ready = go.Figure(
            go.Indicator(
                mode="gauge+number",
                value=kpis["overall_accuracy"],
                number={"suffix": "%"},
                title={"text": "Exam Readiness"},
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
        fig_ready.update_layout(
            height=285,
            margin=dict(l=18, r=18, t=42, b=10),
            template="plotly_dark",
            paper_bgcolor="rgba(0,0,0,0)",
        )
        st.plotly_chart(fig_ready, width="stretch")

    history = analytics_engine.get_attempt_history()
    with c1:
        if history:
            labels = [f"#{i + 1} ({h['quiz_id'][-4:]})" for i, h in enumerate(history)]
            scores = [h["score_pct"] for h in history]
            fig_trend = px.area(
                x=labels,
                y=scores,
                markers=True,
                title="Score Progression (%)",
                labels={"x": "Attempt", "y": "Score (%)"},
                template="plotly_dark",
                range_y=[0, 105],
            )
            fig_trend.update_traces(
                line=dict(color="#38bdf8", width=3),
                fillcolor="rgba(56, 189, 248, 0.18)",
                marker=dict(size=8),
            )
            fig_trend.update_layout(
                height=285,
                margin=dict(l=10, r=10, t=42, b=10),
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
            )
            st.plotly_chart(fig_trend, width="stretch")

    diff_rows = analytics_engine.get_difficulty_breakdown()
    with c2:
        if diff_rows:
            fig_diff = px.bar(
                diff_rows,
                x="difficulty",
                y="accuracy_pct",
                text="accuracy_pct",
                color="difficulty",
                color_discrete_map={"Easy": "#4ade80", "Medium": "#fbbf24", "Hard": "#f87171"},
                title="Accuracy by Difficulty",
                labels={"difficulty": "Difficulty", "accuracy_pct": "Accuracy (%)"},
                template="plotly_dark",
                range_y=[0, 110],
            )
            fig_diff.update_traces(texttemplate="%{text:.0f}%", textposition="outside")
            fig_diff.update_layout(
                height=285,
                margin=dict(l=10, r=10, t=42, b=10),
                showlegend=False,
                paper_bgcolor="rgba(0,0,0,0)",
                plot_bgcolor="rgba(0,0,0,0)",
            )
            st.plotly_chart(fig_diff, width="stretch")

    mastery_list = analytics_engine.get_topic_mastery()
    if mastery_list:
        st.markdown("### Topic Mastery Matrix")
        chart_data = [
            {
                "Topic": m.topic,
                "Mastery (%)": m.weighted_mastery_pct,
                "Status": m.status,
                "Attempts": m.attempts,
            }
            for m in mastery_list
        ]
        fig_mastery = px.bar(
            chart_data,
            x="Mastery (%)",
            y="Topic",
            color="Status",
            orientation="h",
            text="Mastery (%)",
            template="plotly_dark",
            color_discrete_map={
                "Critical": "#f87171",
                "Needs Practice": "#fbbf24",
                "Proficient": "#38bdf8",
                "Mastered": "#4ade80",
            },
            range_x=[0, 110],
            title="Difficulty-Weighted Mastery by Topic",
        )
        fig_mastery.update_traces(texttemplate="%{text:.1f}%", textposition="outside")
        fig_mastery.update_layout(
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
        )
        st.plotly_chart(fig_mastery, width="stretch")

    weak_topics = analytics_engine.get_weak_topics(threshold=75.0)
    st.markdown("### Weak-Topic Identification & Personalized Revision Plan")

    if not weak_topics:
        st.success(
            "No weak topics detected! Every tested topic is currently at Proficient or Mastered (>= 75%)."
        )
    else:
        for w in weak_topics:
            refs = ", ".join(w.source_refs[:3]) if w.source_refs else "Uploaded Notes"
            with st.container(border=True):
                w1, w2 = st.columns([4.2, 1.2])
                with w1:
                    st.markdown(
                        f"**{w.topic}** - Mastery: **{w.weighted_mastery_pct}%** ({w.correct}/{w.attempts}) "
                        f"{status_badge(w.status)}  \n"
                        f"<span style='color:#94a3b8;font-size:0.84rem;'>References: {refs}</span>",
                        unsafe_allow_html=True,
                    )
                with w2:
                    if st.button("Practice", key=f"prac_{w.topic}", width="stretch"):
                        st.session_state["remedial_topics"] = [w.topic]
                        st.info(f"Queued {w.topic}. Open the Interactive MCQ Quiz tab.")

        b1, b2 = st.columns([1.4, 1.0])
        if b1.button("Generate AI Personalized Revision Plan", type="primary", width="stretch"):
            with st.spinner("Retrieving exact study pages & building your personalized revision roadmap..."):
                plan = analytics_engine.generate_revision_recommendations(
                    vector_store=vector_store,
                    llm_client=llm_client,
                    max_topics=5,
                )
                st.session_state["revision_plan"] = plan

        if b2.button("Queue All Weak Topics for Quiz", width="stretch"):
            st.session_state["remedial_topics"] = [w.topic for w in weak_topics[:5]]
            st.info(
                "Weak topics queued! Switch to the Interactive MCQ Quiz tab - your weak topics are pre-selected."
            )

        plan_items = st.session_state.get("revision_plan", [])
        for item in plan_items:
            with st.container(border=True):
                st.markdown(
                    f"#### {item.topic} - {item.mastery_pct}% Mastery "
                    f"{status_badge(item.status)} "
                    f'<span class="badge badge-purple">{item.priority}</span>',
                    unsafe_allow_html=True,
                )
                if item.recommended_pages:
                    st.caption("Recommended Pages to Re-Read: " + "  |  ".join(item.recommended_pages))
                st.markdown(item.action_plan)

    st.divider()
    if history:
        with st.expander("Recent Quiz Attempts Log", expanded=False):
            st.dataframe(
                [
                    {
                        "Quiz ID": h["quiz_id"],
                        "Title": h["title"],
                        "Score (%)": h["score_pct"],
                        "Correct": f"{h['correct_count']}/{h['total_questions']}",
                        "Duration (s)": int(h["duration_seconds"]),
                    }
                    for h in reversed(history)
                ],
                width="stretch",
                hide_index=True,
            )

        report_lines = [
            "# ScholarRAG Pro - Student Performance Report",
            f"- **Quizzes Completed:** {kpis['total_quizzes']}",
            f"- **Overall Accuracy:** {kpis['overall_accuracy']}% ({kpis['total_correct']}/{kpis['total_questions']})",
            f"- **Average Score:** {kpis['avg_score']}% | **Best Score:** {kpis['best_score']}%",
            "\n## Topic Mastery",
        ]
        for m in mastery_list:
            report_lines.append(f"- **{m.topic}**: {m.weighted_mastery_pct}% ({m.status}) - {m.correct}/{m.attempts}")
        st.download_button(
            "Download Full Performance Report (.md)",
            data="\n".join(report_lines),
            file_name="ScholarRAG_Performance_Report.md",
            mime="text/markdown",
            width="stretch",
        )

    with st.expander("Reset Analytics Data"):
        if st.button("Clear All Quiz History", type="secondary"):
            analytics_engine.clear_history()
            st.session_state.pop("revision_plan", None)
            st.warning("Quiz analytics history cleared.")
            st.rerun()
