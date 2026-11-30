# Step 3 — Question Paper Generation (Standalone Copy)

This folder is a **self-contained copy** of all **Step 3 (Question Paper Generation)** components from **ScholarRAG Pro**, allowing it to be reviewed, tested, or run completely independently.

## Included Components

| File | Responsibility |
| --- | --- |
| `models.py` | Pydantic schemas (`PaperConfig`, `SectionBlueprint`, `DifficultyDistribution`, `GeneratedPaper`, `QuestionItem`, `MarkingPoint`, `PYQAnalysis`) and default exam blueprints (`Midsem`, `Endsem`, `Unit Quiz`, `PYQ Mock`, `Custom`). |
| `pyq_analyzer.py` | Analyzes uploaded Previous Year Question Papers (PYQs) to extract recurring high-weightage topics, historical marks patterns, section structures, and Bloom's taxonomy distributions. |
| `paper_generator.py` | Generates Midsem, Endsem, Custom, and PYQ-guided Mock Papers + full **Model Answers** & **Marking Rubrics** via Gemini API (`google-genai` Interactions API, `gemini-4-hydrogen` default), with an offline template fallback when no API key is configured. |
| `exporters.py` | Renders print-ready University Exam **PDFs**, separate **Answer Key & Marking Scheme PDFs** (via ReportLab), **Markdown**, and **JSON**. |
| `ui_question_paper.py` | Reusable Streamlit UI component with interactive blueprint editor, difficulty sliders, PYQ Intelligence Panel, Plotly analytics charts, and download buttons. |
| `standalone_app.py` | Ready-to-run standalone Streamlit app bundling PDF upload, built-in demo notes + PYQ, and the Step 3 UI. |

## Run Standalone

```bash
streamlit run "step 3/standalone_app.py"
```

Optional: Set `GEMINI_API_KEY` in a `.env` file or paste it in the sidebar for full Gemini 4 authoring.
