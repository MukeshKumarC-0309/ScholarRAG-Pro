"""Module 5C / Step 3 UI: Question Paper, PYQ Mock & Answer Key Generator Interface."""

from __future__ import annotations

import plotly.express as px
import streamlit as st

from src.llm_client import GeminiLLMClient
from src.question_paper import (
    DifficultyDistribution,
    GeneratedPaper,
    PaperConfig,
    PaperExporter,
    PYQAnalyzer,
    QuestionPaperGenerator,
    SectionBlueprint,
    get_default_blueprint,
)
from src.ui.styles import difficulty_badge, render_kpi_card
from src.vector_store import NumpyVectorStore


def render_question_paper_tab(
    vector_store: NumpyVectorStore,
    llm_client: GeminiLLMClient,
) -> None:
    st.subheader("Question Paper & PYQ Mock Studio")
    st.caption(
        "Generate university-grade Midsem, Endsem, Unit Quiz, or PYQ-Guided Mock Papers "
        "with configurable marks & difficulty distributions, Bloom's taxonomy tags, complete Answer Keys, "
        "Marking Rubrics, and print-ready PDF / Markdown / JSON exports."
    )

    if vector_store.total_chunks == 0:
        st.warning(
            "No documents indexed yet. Click Load Demo Course Pack at the top or upload PDFs in Knowledge Base."
        )
        return

    study_docs = [
        d.doc_name for d in vector_store.documents.values() if d.doc_type != "pyq"
    ]
    pyq_chunks = vector_store.get_chunks_by_filter(doc_types=["pyq"])
    pyq_analysis = PYQAnalyzer().analyze_chunks(pyq_chunks) if pyq_chunks else None

    if pyq_analysis and pyq_analysis.detected_questions_count > 0:
        with st.expander(
            f"PYQ Intelligence Dashboard - {len(pyq_analysis.pyq_files)} paper(s), "
            f"{pyq_analysis.detected_questions_count} past questions analyzed",
            expanded=False,
        ):
            p1, p2 = st.columns([1.35, 1.0])
            with p1:
                if pyq_analysis.top_recurring_topics:
                    fig_pyq = px.bar(
                        x=[f for _, f in pyq_analysis.top_recurring_topics[:8]],
                        y=[t for t, _ in pyq_analysis.top_recurring_topics[:8]],
                        orientation="h",
                        title="Most Frequently Tested Topics in PYQs",
                        labels={"x": "Frequency", "y": "Topic"},
                        template="plotly_dark",
                        color_discrete_sequence=["#a78bfa"],
                    )
                    fig_pyq.update_layout(
                        height=260,
                        margin=dict(l=10, r=10, t=38, b=10),
                        yaxis=dict(autorange="reversed"),
                        paper_bgcolor="rgba(0,0,0,0)",
                        plot_bgcolor="rgba(0,0,0,0)",
                    )
                    st.plotly_chart(fig_pyq, width="stretch")
            with p2:
                if pyq_analysis.marks_pattern:
                    st.markdown("**Historical Marks Pattern:**")
                    for m_label, cnt in pyq_analysis.marks_pattern.items():
                        st.markdown(f"- **{m_label}**: {cnt} question(s)")
                if pyq_analysis.bloom_distribution:
                    st.markdown("**Bloom's Cognitive Profile:**")
                    pills = "".join(
                        f'<span class="badge badge-blue">{lvl}: {cnt}</span>'
                        for lvl, cnt in pyq_analysis.bloom_distribution.items()
                    )
                    st.markdown(pills, unsafe_allow_html=True)
                if pyq_analysis.sample_questions:
                    st.markdown("**Sample Past Questions:**")
                    for sq in pyq_analysis.sample_questions[:3]:
                        st.caption(f"- {sq}")

    with st.container(border=True):
        st.markdown("### Exam Paper Configuration")

        exam_type = st.segmented_control(
            "Select Exam Preset",
            options=["Midsem", "Endsem", "PYQ Mock", "Unit Quiz", "Custom"],
            default="Endsem",
            key="qp_exam_type",
        ) or "Endsem"

        r1c1, r1c2, r1c3, r1c4 = st.columns([1.6, 1.0, 1.6, 0.95])
        course_title = r1c1.text_input("Course Title", value="Computer Science Core", key="qp_course_title")
        course_code = r1c2.text_input("Course Code", value="CS301", key="qp_course_code")
        institution = r1c3.text_input(
            "Institution / Department",
            value="Department of Computer Science & Engineering",
            key="qp_institution",
        )

        default_duration, default_sections = get_default_blueprint(exam_type)  # type: ignore[arg-type]
        duration_minutes = r1c4.number_input(
            "Mins", min_value=20, max_value=300, value=default_duration, step=15
        )

        r2c1, r2c2, r2c3 = st.columns([1.4, 1.4, 1.0])
        selected_docs = r2c1.multiselect(
            "Source Study Documents (empty = all)",
            options=study_docs or [d.doc_name for d in vector_store.documents.values()],
            default=[],
        )
        detected_topics = vector_store.get_all_topics(doc_type="study_material") or vector_store.get_all_topics()
        focus_topics = r2c2.multiselect(
            "Focus Topics (optional)",
            options=detected_topics,
            default=[],
        )
        pyq_guided = r2c3.toggle(
            "PYQ-Guided Weightage",
            value=(exam_type == "PYQ Mock") or bool(pyq_chunks),
            disabled=not bool(pyq_chunks),
            help="Align generated topics and question style with uploaded PYQs.",
        )

        st.markdown("#### Difficulty Distribution (%)")
        d1, d2, d3 = st.columns(3)
        easy_pct = d1.slider("Easy %", 0, 100, 30, step=5)
        medium_pct = d2.slider("Medium %", 0, 100 - easy_pct, min(45, 100 - easy_pct), step=5)
        hard_pct = 100 - easy_pct - medium_pct
        d3.metric("Hard % (Auto-balanced)", f"{hard_pct}%")

        with st.expander("Customize Sections, Marks & Internal Choice (OR)", expanded=False):
            num_sections = st.number_input(
                "Number of Sections",
                min_value=1,
                max_value=5,
                value=len(default_sections),
                key=f"qp_num_sec_{exam_type}",
            )
            sections: list[SectionBlueprint] = []
            for idx in range(int(num_sections)):
                preset = (
                    default_sections[idx]
                    if idx < len(default_sections)
                    else SectionBlueprint(
                        title=f"Section {chr(65 + idx)} - Extended Problems",
                        question_type="Analytical",
                        num_questions=3,
                        marks_per_question=5,
                        has_internal_choice=False,
                    )
                )
                sc1, sc2, sc3, sc4, sc5 = st.columns([2.1, 1.5, 0.85, 0.9, 0.95])
                s_title = sc1.text_input(
                    f"Section {idx + 1} Title",
                    value=preset.title,
                    key=f"qp_sec_title_{exam_type}_{idx}",
                )
                s_type = sc2.selectbox(
                    "Question Style",
                    options=[
                        "Short Answer",
                        "Analytical / Problem Solving",
                        "Long Descriptive / Design",
                        "Case Study / Application",
                        "Numerical / Derivation",
                    ],
                    index=0
                    if "Short" in preset.question_type
                    else (2 if "Long" in preset.question_type else 1),
                    key=f"qp_sec_type_{exam_type}_{idx}",
                )
                s_count = sc3.number_input(
                    "Questions",
                    min_value=1,
                    max_value=15,
                    value=preset.num_questions,
                    key=f"qp_sec_cnt_{exam_type}_{idx}",
                )
                s_marks = sc4.number_input(
                    "Marks Each",
                    min_value=1,
                    max_value=25,
                    value=preset.marks_per_question,
                    key=f"qp_sec_m_{exam_type}_{idx}",
                )
                s_choice = sc5.checkbox(
                    "Internal OR",
                    value=preset.has_internal_choice,
                    key=f"qp_sec_or_{exam_type}_{idx}",
                )
                sections.append(
                    SectionBlueprint(
                        title=s_title,
                        question_type=s_type,
                        num_questions=int(s_count),
                        marks_per_question=int(s_marks),
                        has_internal_choice=s_choice,
                    )
                )

        total_planned_marks = sum(s.section_marks for s in sections)
        total_planned_qs = sum(s.num_questions for s in sections)
        b1, b2, b3, b4 = st.columns(4)
        with b1:
            render_kpi_card("Exam Format", exam_type, f"{int(duration_minutes)} mins", "blue")
        with b2:
            render_kpi_card("Total Marks", total_planned_marks, f"{len(sections)} section(s)", "teal")
        with b3:
            render_kpi_card("Questions", total_planned_qs, "With Answer Key + Rubric", "purple")
        with b4:
            render_kpi_card("Difficulty Mix", f"{easy_pct}/{medium_pct}/{hard_pct}", "Easy / Med / Hard %", "amber")

        if st.button("Generate Question Paper & Answer Key", type="primary", width="stretch"):
            config = PaperConfig(
                exam_type=exam_type,  # type: ignore[arg-type]
                course_title=course_title,
                course_code=course_code,
                institution=institution,
                duration_minutes=int(duration_minutes),
                difficulty=DifficultyDistribution(
                    easy_pct=easy_pct, medium_pct=medium_pct, hard_pct=hard_pct
                ),
                sections=sections,
                focus_topics=focus_topics,
                include_answer_key=True,
                include_marking_rubric=True,
                pyq_guided=pyq_guided,
            )
            generator = QuestionPaperGenerator(vector_store=vector_store, llm_client=llm_client)
            with st.spinner("Authoring grounded exam paper, model answers & marking rubrics..."):
                try:
                    paper = generator.generate(
                        config=config,
                        selected_docs=selected_docs or None,
                        pyq_analysis=pyq_analysis if pyq_guided else None,
                    )
                    st.session_state["generated_paper"] = paper
                    st.success(
                        f"Generated {paper.exam_type} paper ({paper.paper_id}) - {paper.total_marks} Marks."
                    )
                except Exception as exc:
                    st.error(f"Failed to generate question paper: {exc}")

    paper: GeneratedPaper | None = st.session_state.get("generated_paper")
    if paper is None:
        return

    st.divider()
    if paper.used_fallback:
        st.info(
            "Generated in Offline Template Mode (no GEMINI_API_KEY). "
            "Paste your Gemini API key in the sidebar for custom Gemini 4 authored exam papers."
        )

    e1, e2, e3, e4 = st.columns(4)
    e1.download_button(
        "Download Paper (PDF)",
        data=PaperExporter.to_pdf_bytes(paper, include_answers=False),
        file_name=f"{paper.course_code}_{paper.exam_type}_Paper.pdf",
        mime="application/pdf",
        width="stretch",
    )
    e2.download_button(
        "Download Answer Key (PDF)",
        data=PaperExporter.to_pdf_bytes(paper, include_answers=True),
        file_name=f"{paper.course_code}_{paper.exam_type}_AnswerKey.pdf",
        mime="application/pdf",
        width="stretch",
    )
    e3.download_button(
        "Download Markdown (.md)",
        data=PaperExporter.to_markdown(paper, include_answers=True),
        file_name=f"{paper.course_code}_{paper.exam_type}_Full.md",
        mime="text/markdown",
        width="stretch",
    )
    e4.download_button(
        "Download JSON",
        data=PaperExporter.to_json(paper),
        file_name=f"{paper.course_code}_{paper.exam_type}.json",
        mime="application/json",
        width="stretch",
    )

    tab_paper, tab_key, tab_analytics = st.tabs(
        ["Formatted Question Paper", "Answer Key & Marking Scheme", "Paper Blueprint Analytics"]
    )

    with tab_paper:
        pyq_pill = '<span class="badge badge-purple">PYQ-Aligned</span>' if paper.pyq_aligned else ""
        st.markdown(
            f"""
            <div class="exam-sheet-header">
                <h2>{paper.institution}</h2>
                <p><strong>{paper.exam_type} Examination - {paper.course_title} ({paper.course_code})</strong></p>
                <p style="margin-top:0.45rem;">
                    <span class="badge badge-slate">Paper ID: {paper.paper_id}</span>
                    <span class="badge badge-blue">Time: {paper.duration_minutes} Mins</span>
                    <span class="badge badge-teal">Max Marks: {paper.total_marks}</span>
                    {pyq_pill}
                </p>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if paper.general_instructions:
            with st.expander("General Instructions", expanded=True):
                for idx, inst in enumerate(paper.general_instructions, start=1):
                    st.markdown(f"{idx}. {inst}")

        for sec in paper.sections:
            st.markdown(f"#### {sec.title} - *{sec.total_marks} Marks*")
            st.caption(sec.instructions)
            for q in sec.questions:
                or_html = (
                    f'<div class="or-divider">-- OR --</div><div>{q.or_alternative}</div>'
                    if q.or_alternative
                    else ""
                )
                st.markdown(
                    f"""
                    <div class="question-card">
                        <div style="display:flex; justify-content:space-between; gap:1rem;">
                            <div><strong>{q.q_number}.</strong> {q.question_text}</div>
                            <div style="white-space:nowrap;"><strong>[{q.marks} Marks]</strong></div>
                        </div>
                        {or_html}
                        <div style="margin-top:0.55rem;">
                            {difficulty_badge(q.difficulty)}
                            <span class="badge badge-blue">{q.bloom_level}</span>
                            <span class="badge badge-slate">{q.topic}</span>
                        </div>
                    </div>
                    """,
                    unsafe_allow_html=True,
                )

    with tab_key:
        for sec in paper.sections:
            st.markdown(f"#### {sec.title}")
            for q in sec.questions:
                with st.expander(f"{q.q_number} ({q.marks}M) - {q.topic} [{q.source_doc}, p. {q.source_page}]"):
                    st.markdown(f"**Question:** {q.question_text}")
                    st.markdown(f"**Model Answer:**\n\n{q.model_answer}")
                    if q.key_terms:
                        pills = "".join(
                            f'<span class="badge badge-teal">{t}</span>' for t in q.key_terms
                        )
                        st.markdown(f"**Expected Key Terms:** {pills}", unsafe_allow_html=True)
                    if q.marking_rubric:
                        st.markdown("**Marking Rubric:**")
                        for pt in q.marking_rubric:
                            st.markdown(f"- {pt.criterion} - **{pt.marks}M**")

    with tab_analytics:
        a1, a2 = st.columns(2)
        diff_data = paper.difficulty_breakdown()
        fig_diff = px.pie(
            names=list(diff_data.keys()),
            values=list(diff_data.values()),
            title="Difficulty Distribution",
            color=list(diff_data.keys()),
            color_discrete_map={"Easy": "#4ade80", "Medium": "#fbbf24", "Hard": "#f87171"},
            template="plotly_dark",
            hole=0.45,
        )
        fig_diff.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
        a1.plotly_chart(fig_diff, width="stretch")

        bloom_data = paper.bloom_breakdown()
        fig_bloom = px.bar(
            x=list(bloom_data.keys()),
            y=list(bloom_data.values()),
            title="Bloom's Taxonomy Coverage",
            labels={"x": "Cognitive Level", "y": "Questions"},
            template="plotly_dark",
            color_discrete_sequence=["#38bdf8"],
        )
        fig_bloom.update_layout(paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
        a2.plotly_chart(fig_bloom, width="stretch")

        topic_marks = paper.topic_marks_breakdown()
        fig_topics = px.bar(
            x=list(topic_marks.values()),
            y=list(topic_marks.keys()),
            orientation="h",
            title="Marks Allocation by Topic",
            labels={"x": "Marks", "y": "Topic"},
            template="plotly_dark",
            color_discrete_sequence=["#818cf8"],
        )
        fig_topics.update_layout(
            yaxis=dict(autorange="reversed"),
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
        )
        st.plotly_chart(fig_topics, width="stretch")
