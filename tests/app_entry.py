"""Entry point used by the app tests (runs app.py exactly as Streamlit would)."""
import os
import runpy
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
if os.environ.get("LPA_TEST_STUB_TABLES"):
    # Only for CI containers whose pyarrow build can't render tables; never needed on a normal install.
    import streamlit as st
    st.dataframe = lambda *a, **k: st.text("table")
    st.data_editor = lambda df, **k: df
runpy.run_path(str(ROOT / "app.py"), run_name="__main__")
