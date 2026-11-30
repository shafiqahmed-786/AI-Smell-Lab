"""AI Smell Lab 2.0 - Streamlit entry point.  Run:  streamlit run app.py"""
import streamlit as st

from smell_lab.ui import pages

st.set_page_config(page_title="AI Smell Lab 2.0", page_icon="🧪", layout="wide")

PAGES = {
    "Home": pages.home, "Sniff Lab": pages.sniff_lab, "Molecule Explorer": pages.molecule_explorer,
    "Batch Analyzer": pages.batch_analyzer, "Mixture Lab": pages.mixture_lab,
    "Molecular Similarity": pages.similarity, "Odor Map": pages.odor_map, "Electronic Nose": pages.electronic_nose,
    "Research Dashboard": pages.research_dashboard, "Hardware Lab": pages.hardware_lab,
    "About & Limitations": pages.about,
}
st.sidebar.title("AI Smell Lab 2.0")
choice = st.sidebar.radio("Section", list(PAGES))
st.sidebar.caption("Molecular predictions: research model, CPU-only, offline. E-nose: SIMULATION only.")
PAGES[choice]()
