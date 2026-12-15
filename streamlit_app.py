import pymupdf  # pymupdf
import pydantic
import rapidfuzz
import streamlit as st

st.set_page_config(page_title="NDA Clause Extractor", layout="wide")
st.title("NDA Clause & Field Extractor")

if "GEMINI_API_KEY" in st.secrets:
    st.success("Environment ready and API key detected.")
else:
    st.error("API key missing from .streamlit/secrets.toml")
