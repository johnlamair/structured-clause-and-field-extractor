import os
import re
import pymupdf
from google import genai
from google.genai import types
from rapidfuzz import fuzz

from schemas import EmploymentContractExtraction, ExtractedField


# extract page-tagged text from PDF
def extract_pages(pdf_source: str | bytes) -> list[dict]:
    """Reads a PDF from a file path or raw bytes and returns per-page text."""
    doc = (
        pymupdf.open(stream=pdf_source, filetype="pdf")
        if isinstance(pdf_source, bytes)
        else pymupdf.open(pdf_source)
    )
    pages = []
    for idx, page in enumerate(doc, start=1):
        text = page.get_text("text").strip()
        pages.append({"page_num": idx, "text": text})
    doc.close()
    return pages

def format_prompt_document(pages: list[dict]) -> str:
    """Joins pages with explicit [PAGE N] markers for the LLM."""
    return "\n\n".join(
        f"[PAGE {p['page_num']}]\n{p['text']}" for p in pages if p["text"]
    )

# configure Gemini Structured Output API call
SYSTEM_INSTRUCTION = """
You are a senior management-side employment attorney conducting M&A contract due diligence.
Extract the requested fields strictly from the provided employment agreement text.

Rules:
1. Never guess or infer terms not explicitly written in the contract. If silent, set found=False and value=None.
2. For verbatim_quote, copy an exact, contiguous excerpt word-for-word from the document. Do not alter punctuation or use ellipses (...).
3. Apply the Employer Playbook Rule in each field's schema description accurately to set risk_flag and risk_reason.
4. Leave verified=False, match_score=0.0, and page_number=None (these are computed post-extraction).
"""

def call_llm_extractor(
        tagged_text: str, api_key: str, model_name: str = "gemini-3.5-flash-lite"
) -> EmploymentContractExtraction:
    """Calls Gemini with Structured Outputs and validates into Pydantic."""
    client = genai.Client(api_key=api_key)

    response = client.models.generate_content(
        model=model_name,
        contents=f"Analyze this executive employment agreement:\n\n{tagged_text}",
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_INSTRUCTION,
            response_mime_type="application/json",
            response_schema=EmploymentContractExtraction,
            temperature=0.0,
        ),
    )
    # response.parsed is already an EmploymentContractExtraction instance
    if isinstance(response.parsed, EmploymentContractExtraction):
        return response.parsed

    return EmploymentContractExtraction.model_validate_json(response.text or "{}")

# verify quotes against source PDF with rapidfuzz and populate verification fields
def _normalize_ws(text: str) -> str:
    """Collapses line breaks and multiple spaces so PDF wrapping doesn't break matches."""
    return re.sub(r"\s+", " ", text).strip().lower()


def verify_quotes(
        extraction: EmploymentContractExtraction,
        pages: list[dict],
        threshold: float = 85.0,
) -> EmploymentContractExtraction:
    """Checks every verbatim_quote against every PDF page and populates verification fields."""
    normalized_pages = [
        (p["page_num"], _normalize_ws(p["text"])) for p in pages if p["text"]
    ]

    clause_fields = [
        extraction.role_and_base_salary,
        extraction.employment_term,
        extraction.severance_without_cause,
        extraction.good_reason_trigger,
        extraction.restrictive_covenants,
        extraction.governing_law_and_arbitration,
    ]

    for field in clause_fields:
        if not field.found or not field.verbatim_quote:
            field.verified = False
            field.match_score = 0.0
            field.page_number = None
            continue

        clean_quote = _normalize_ws(field.verbatim_quote)
        best_score = 0.0
        best_page = None

        for page_num, clean_page in normalized_pages:
            score = fuzz.partial_ratio(clean_quote, clean_page)
            if score > best_score:
                best_score = score
                best_page = page_num

        field.match_score = round(best_score, 1)
        field.page_number = best_page
        field.verified = best_score >= threshold

    return extraction

def process_contract(
        pdf_source: str | bytes, api_key: str
) -> EmploymentContractExtraction:
    """End-to-end extraction and deterministic verification for one PDF."""
    pages = extract_pages(pdf_source)
    tagged_text = format_prompt_document(pages)
    extraction = call_llm_extractor(tagged_text, api_key=api_key)
    return verify_quotes(extraction, pages)


if __name__ == "__main__":
    import glob
    import tomllib

    with open(".streamlit/secrets.toml", "rb") as f:
        secrets = tomllib.load(f)

    sample_files = sorted(glob.glob("sample_contracts/*.pdf"))
    if not sample_files:
        raise FileNotFoundError("No PDFs found in sample_contracts/")

    result = process_contract(sample_files[0], api_key=secrets["GEMINI_API_KEY"])
    print(result.model_dump_json(indent=2))
