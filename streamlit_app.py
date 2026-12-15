import pymupdf  # fitz
import pydantic
import rapidfuzz
import streamlit as st
from extractor import Contract

available_files = Contract.list_available("sample_contracts")
if not available_files:
    st.warning("No PDF contracts found in the 'sample_contracts' folder.")
    st.stop()

selected_file = st.selectbox(
    "Select a contract to process:",
    options=available_files,
    format_func=lambda path: path.name
)

# If a file is selected, load the contract and display its details
if selected_file:
    contract = Contract(selected_file)

    st.subheader(f"Loaded: {contract.name} ({len(contract.pages)} pages)")

    # Preview the first page
    st.text_area("Page 1 Preview", contract.pages[0].content, height=300)

