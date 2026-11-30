"""Step 3 â€” Standalone Visual Streamlit UI Component for Question Paper Generation."""

from __future__ import annotations

import plotly.express as px
import streamlit as st

from exporters import PaperExporter
from models import (
    DifficultyDistribution,
    GeneratedPaper,
    PaperConfig,
    SectionBlueprint,
    StudyChunk,
    get_default_blueprint,
)
from paper_generator import StandalonePaperGenerator
from pyq_analyzer import PYQAnalyzer, extract_topics


def _diff_badge(level: str) -> str:
    colors = {
        "Easy": ("#dcfce7", "#166534"),
        "Medium": ("#fef3c7", "#92400e"),
        "Hard": ("#fee2e2", "#991b1b"),
    }
    bg, fg = colors.get(level, ("#e2e8f0", "#334155"))
    return (
        f'<span style="background:{bg};color:{fg};padding:2px 9px;border-radius:999px;'
        f'font-size:0.76rem;font-weight:600;margin-right:6px;">{level}</span>'
    )


def render_step3_ui(
    study_chunks: list[StudyChunk],
    pyq_chunks: list[StudyChunk],
    generator: StandalonePaperGenerator,
) -> None:
    """Render the complete Step 3 Question Paper, PYQ Mock & Answer Key Generator UI."""
    st.subheader("ðŸ“ Step 3: Question Paper, PYQ Mock & Answer Key Studio")

    if not study_chunks:
        st.warning("Upload at least one Study Material PDF/TXT or load the Demo Pack in the sidebar.")
        return

    pyq_analysis = PYQAnalyzer().analyze_chunks(pyq_chunks) if pyq_chunks else None

    if pyq_analysis and pyq_analysis.detected_questions_count > 0:
        with st.expander(
            f"ðŸ”Ž PYQ Intelligence Dashboard â€” {len(pyq_analysis.pyq_files)} paper(s), "
            f"{pyq_analysis.detected_questions_count} past questions detected",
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
                        color_discrete_sequence=["#7c3aed"],
                    )
                    fig_pyq.update_layout(
                        height=250,
                        margin=dict(l=10, r=10, t=38, b=10),
                        yaxis=dict(autorange="reversed"),
                    )
                    st.plotly_chart(fig_pyq, width='stretch')
            with p2:
                if pyq_analysis.marks_pattern:
                    st.markdown("**Marks Pattern:**")
                    for k, v in pyq_analysis.marks_pattern.items():
                        st.write(f"- **{k}**: {v}")
                if pyq_analysis.bloom_distribution:
                    st.markdown("**Bloom's Taxonomy Profile:**")
                    for k, v in pyq_analysis.bloom_distribution.items():
                        st.write(f"- **{k}**: {v}")

    with st.container(border=True):
        st.markdown("### âš™ï¸ Exam Paper Configuration")
        exam_type = st.segmented_control(
            "Select Exam Preset",
            options=["Midsem", "Endsem", "PYQ Mock", "Unit Quiz", "Custom"],
            default="Endsem",
            key="s3_exam_type",
        ) or "Endsem"

        r1c1, r1c2, r1c3, r1c4 = st.columns([1.6, 1.0, 1.6, 0.95])
        course_title = r1c1.text_input("Course Title", value="Computer Science Core", key="s3_course")
        course_code = r1c2.text_input("Course Code", value="CS301", key="s3_code")
        institution = r1c3.text_input(
            "Institution / Department",
            value="Department of Computer Science & Engineering",
            key="s3_inst",
        )
        default_dur, default_secs = get_default_blueprint(exam_type)  # type: ignore[arg-type]
        duration_minutes = r1c4.number_input("Mins", 20, 300, default_dur, step=15)

        r2c1, r2c2 = st.columns([2.0, 1.0])
        all_topics = extract_topics(" ".join(c.text for c in study_chunks), top_n=15)
        focus_topics = r2c1.multiselect("Focus Topics (optional)", options=all_topics, default=[])
        pyq_guided = r2c2.toggle(
            "PYQ-Guided Mock Weightage",
            value=(exam_type == "PYQ Mock") or bool(pyq_chunks),
            disabled=not bool(pyq_chunks),
        )

        st.markdown("#### ðŸŽšï¸ Difficulty Distribution (%)")
        d1, d2, d3 = st.columns(3)
        easy_pct = d1.slider("Easy %", 0, 100, 30, step=5, key="s3_easy")
        medium_pct = d2.slider("Medium %", 0, 100 - easy_pct, min(45, 100 - easy_pct), step=5, key="s3_med")
        hard_pct = 100 - easy_pct - medium_pct
        d3.metric("Hard %", f"{hard_pct}%")

        with st.expander("ðŸ“ Customize Sections, Marks & Internal Choice (OR)", expanded=False):
            num_sections = st.number_input(
                "Number of Sections", min_value=1, max_value=5, value=len(default_secs), key=f"s3_nsec_{exam_type}"
            )
            sections: list[SectionBlueprint] = []
            for idx in range(int(num_sections)):
                preset = (
                    default_secs[idx]
                    if idx < len(default_secs)
                    else SectionBlueprint(
                        title=f"Section {chr(65 + idx)}",
                        question_type="Analytical",
                        num_questions=3,
                        marks_per_question=5,
                    )
                )
                sc1, sc2, sc3, sc4, sc5 = st.columns([2.1, 1.5, 0.85, 0.9, 0.95])
                s_title = sc1.text_input(f"Section {idx + 1} Title", value=preset.title, key=f"s3_t_{exam_type}_{idx}")
                s_type = sc2.selectbox(
                    "Style",
                    options=[
                        "Short Answer",
                        "Analytical / Problem Solving",
                        "Long Descriptive / Design",
                        "Case Study / Application",
                    ],
                    index=0 if "Short" in preset.question_type else (2 if "Long" in preset.question_type else 1),
                    key=f"s3_st_{exam_type}_{idx}",
                )
                s_cnt = sc3.number_input("Questions", 1, 15, preset.num_questions, key=f"s3_c_{exam_type}_{idx}")
                s_marks = sc4.number_input("Marks Each", 1, 25, preset.marks_per_question, key=f"s3_m_{exam_type}_{idx}")
                s_or = sc5.checkbox("Internal OR", value=preset.has_internal_choice, key=f"s3_or_{exam_type}_{idx}")
                sections.append(
                    SectionBlueprint(
                        title=s_title,
                        question_type=s_type,
                        num_questions=int(s_cnt),
                        marks_per_question=int(s_marks),
                        has_internal_choice=s_or,
                    )
                )

        m1, m2, m3 = st.columns(3)
        m1.metric("Exam Format", f"{exam_type} ({int(duration_minutes)}m)")
        m2.metric("Total Questions", sum(s.num_questions for s in sections))
        m3.metric("Total Marks", sum(s.section_marks for s in sections))

        if st.button("âœ¨ Generate Question Paper & Answer Key", type="primary", width='stretch'):
            cfg = PaperConfig(
                exam_type=exam_type,  # type: ignore[arg-type]
                course_title=course_title,
                course_code=course_code,
                institution=institution,
                duration_minutes=int(duration_minutes),
                difficulty=DifficultyDistribution(easy_pct=easy_pct, medium_pct=medium_pct, hard_pct=hard_pct),
                sections=sections,
                focus_topics=focus_topics,
                pyq_guided=pyq_guided,
            )
            with st.spinner("Generating exam paper, model answers & marking scheme..."):
                try:
                    paper = generator.generate(
                        config=cfg,
                        study_chunks=study_chunks,
                        pyq_analysis=pyq_analysis if pyq_guided else None,
                    )
                    st.session_state["s3_paper"] = paper
                    st.success(f"Generated **{paper.exam_type}** paper (`{paper.paper_id}`)!")
                except Exception as exc:
                    st.error(f"Generation failed: {exc}")

    paper: GeneratedPaper | None = st.session_state.get("s3_paper")
    if paper is None:
        return

    st.divider()
    if paper.used_fallback:
        st.info("Offline Template Mode active (no GEMINI_API_KEY). Add your key in the sidebar for full Gemini 4 authoring.")

    e1, e2, e3, e4 = st.columns(4)
    e1.download_button(
        "â¬‡ï¸ Question Paper (PDF)",
        data=PaperExporter.to_pdf_bytes(paper, include_answers=False),
        file_name=f"{paper.course_code}_{paper.exam_type}_Paper.pdf",
        mime="application/pdf",
        width='stretch',
    )
    e2.download_button(
        "â¬‡ï¸ Answer Key & Rubric (PDF)",
        data=PaperExporter.to_pdf_bytes(paper, include_answers=True),
        file_name=f"{paper.course_code}_{paper.exam_type}_AnswerKey.pdf",
        mime="application/pdf",
        width='stretch',
    )
    e3.download_button(
        "â¬‡ï¸ Markdown (.md)",
        data=PaperExporter.to_markdown(paper, include_answers=True),
        file_name=f"{paper.course_code}_{paper.exam_type}.md",
        mime="text/markdown",
        width='stretch',
    )
    e4.download_button(
        "â¬‡ï¸ JSON",
        data=PaperExporter.to_json(paper),
        file_name=f"{paper.course_code}_{paper.exam_type}.json",
        mime="application/json",
        width='stretch',
    )

    tab_p, tab_k, tab_a = st.tabs(["ðŸ“„ Question Paper", "âœ… Answer Key & Rubric", "ðŸ“Š Blueprint Analytics"])
    with tab_p:
        st.markdown(f"### {paper.institution}")
        st.markdown(
            f"**{paper.exam_type} â€” {paper.course_title} ({paper.course_code})** | "
            f"Time: **{paper.duration_minutes} mins** | Max Marks: **{paper.total_marks}**"
        )
        for sec in paper.sections:
            st.markdown(f"#### {sec.title} ({sec.total_marks} Marks)")
            st.caption(sec.instructions)
            for q in sec.questions:
                with st.container(border=True):
                    st.markdown(
                        f"**{q.q_number}.** {q.question_text}  **[{q.marks} Marks]**  \n"
                        f"{_diff_badge(q.difficulty)} `{q.bloom_level}` â€¢ *{q.topic}*",
                        unsafe_allow_html=True,
                    )
                    if q.or_alternative:
                        st.markdown(f"**â€” OR â€”**  \n{q.or_alternative}")

    with tab_k:
        for sec in paper.sections:
            st.markdown(f"#### {sec.title}")
            for q in sec.questions:
                with st.expander(f"{q.q_number} ({q.marks}M) â€” {q.topic} [{q.source_doc}, p. {q.source_page}]"):
                    st.markdown(f"**Model Answer:**\n\n{q.model_answer}")
                    if q.key_terms:
                        st.markdown(f"**Key Terms:** {', '.join(q.key_terms)}")
                    if q.marking_rubric:
                        st.markdown("**Marking Rubric:**")
                        for pt in q.marking_rubric:
                            st.markdown(f"- {pt.criterion} â€” **{pt.marks}M**")

    with tab_a:
        a1, a2 = st.columns(2)
        diff = paper.difficulty_breakdown()
        a1.plotly_chart(
            px.pie(names=list(diff.keys()), values=list(diff.values()), title="Difficulty Split", hole=0.45),
            width='stretch',
        )
        bloom = paper.bloom_breakdown()
        a2.plotly_chart(
            px.bar(x=list(bloom.keys()), y=list(bloom.values()), title="Bloom's Taxonomy", labels={"x": "Level", "y": "Count"}),
            width='stretch',
        )
