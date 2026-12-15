import pymupdf  # fitz
import pydantic
import rapidfuzz
import streamlit as st
import pandas as pd
from pathlib import Path
from extractor import Contract, EmploymentContractExtraction, ExtractedField

st.set_page_config(page_title="Contract Extractor Testbed", layout="wide")
st.title("Contract Extraction Testbed")


@st.cache_data
def load_contract(file_path_str: str) -> Contract:
    """Caches parsed PDF pages for a given contract path."""
    return Contract(Path(file_path_str))


def build_sample_extraction(doc_name: str) -> EmploymentContractExtraction:
    """Provides a fixture to test UI rendering before wiring live LLM output."""
    return EmploymentContractExtraction(
        executive_and_company=f"Acme Corp & Jane Doe (Effective Jan 1, 2026) — {doc_name}",
        role_and_base_salary=ExtractedField(
            value="Chief Financial Officer - $450,000/yr",
            found=True,
            verbatim_quote="Executive shall serve as Chief Financial Officer at an annual base salary of $450,000.",
            risk_flag=False,
            verified=True,
            match_score=99.0,
            page_number=1,
        ),
        employment_term=ExtractedField(
            value="Fixed Term (2 years, 90-day non-renewal notice)",
            found=True,
            verbatim_quote="The initial term shall be two (2) years unless either party gives 90 days written notice.",
            risk_flag=True,
            risk_reason="Requires 90 days advance notice to prevent auto-renewal (exceeds 60-day rule).",
            verified=True,
            match_score=95.5,
            page_number=1,
        ),
        severance_without_cause=ExtractedField(
            value="12 months base salary, no release required",
            found=True,
            verbatim_quote="Company shall pay twelve months of base salary upon termination without Cause.",
            risk_flag=True,
            risk_reason="Severance is not conditioned on signing a Release of Claims.",
            verified=False,
            match_score=62.0,
            page_number=None,
        ),
        good_reason_trigger=ExtractedField(found=False),
        restrictive_covenants=ExtractedField(
            value="12-month non-compete, 24-month non-solicit",
            found=True,
            verbatim_quote="Executive agrees to a 12-month non-competition and 24-month non-solicitation period.",
            risk_flag=False,
            verified=True,
            match_score=97.2,
            page_number=4,
        ),
        governing_law_and_arbitration=ExtractedField(
            value="Delaware law; Mandatory Arbitration",
            found=True,
            verbatim_quote="This Agreement is governed by Delaware law and disputes shall be resolved by binding arbitration.",
            risk_flag=False,
            verified=True,
            match_score=98.0,
            page_number=5,
        ),
    )


available_files = Contract.list_available("sample_contracts")
if not available_files:
    st.warning("No PDFs found in `sample_contracts/`. Add a sample PDF to test.")
    st.stop()

selected_path = st.selectbox(
    "Select a contract PDF",
    options=available_files,
    format_func=lambda p: p.name,
)

contract = load_contract(str(selected_path))
extraction = build_sample_extraction(contract.name)

# summary row table
st.subheader("Flattened Summary Row")
df = pd.DataFrame([extraction.to_flat_row(contract.name)])
st.dataframe(df, hide_index=True, width="stretch")

# inspect extracted field details
with st.expander("Inspect ExtractedField Details & Risk Reasons"):
    st.json(extraction.model_dump())

# inspect extracted pages
with st.expander(f"Inspect Extracted Pages ({len(contract.pages)} pages)"):
    page_idx = st.number_input(
        "Page index",
        min_value=0,
        max_value=max(len(contract.pages) - 1, 0),
        value=0,
        step=1,
    )
    st.text(contract.pages[page_idx].content)

