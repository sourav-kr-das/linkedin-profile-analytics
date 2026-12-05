"""Visual theme: one place for colours, spacing and chart styling."""
import plotly.express as px
import plotly.io as pio
import streamlit as st

BRAND = "#0A66C2"
PALETTE = [BRAND, "#70B5F9", "#057642", "#E7A33E", "#B24020", "#8F5849", "#5E6AD2", "#2E8B8B"]

CSS = """
<style>
/* ---------- layout ---------- */
.block-container {padding-top: 1.4rem; padding-bottom: 2.5rem; max-width: 1400px;}
h1, h2, h3, h4 {letter-spacing: -0.01em;}
/* ---------- page header ---------- */
.lpa-hero {background: linear-gradient(90deg,#0A66C2 0%,#378FE9 100%); color:#fff; border-radius:14px;
           padding:18px 24px; margin-bottom:16px;}
.lpa-hero h1 {color:#fff; font-size:1.55rem; margin:0; padding:0;}
.lpa-hero p {color:#E8F1FB; margin:4px 0 0 0; font-size:0.95rem;}
/* ---------- KPI cards ---------- */
div[data-testid="stMetric"] {background: rgba(10,102,194,0.05); border:1px solid rgba(10,102,194,0.18);
       border-radius:12px; padding:12px 16px; height:100%;}
div[data-testid="stMetricLabel"] p {font-size:0.82rem; color:#56687A;}
/* ---------- insight cards ---------- */
.lpa-insight {border-left:4px solid #0A66C2; background:rgba(10,102,194,0.05); border-radius:8px;
              padding:10px 14px; margin-bottom:8px; font-size:0.93rem;}
.lpa-insight.warn {border-left-color:#E7A33E; background:rgba(231,163,62,0.08);}
.lpa-section {font-size:1.05rem; font-weight:650; margin:18px 0 6px 0; color:#1D2226;}
.lpa-muted {color:#6B7785; font-size:0.85rem;}
.lpa-badge {display:inline-block; padding:2px 10px; border-radius:999px; font-size:0.78rem; font-weight:600;}
/* ---------- sidebar ---------- */
section[data-testid="stSidebar"] {background:#F7F9FC; border-right:1px solid #E3E8EF;}
section[data-testid="stSidebar"] [data-testid="stVerticalBlock"] {gap:0.5rem;}
.sb-brand {display:flex; align-items:center; gap:10px; padding:2px 2px 12px; border-bottom:1px solid #E3E8EF;}
.sb-logo {width:34px; height:34px; border-radius:8px; background:#0A66C2; color:#fff; display:flex;
          align-items:center; justify-content:center; font-weight:700; font-size:17px;}
.sb-title {font-weight:700; font-size:15px; color:#1D2226; line-height:1.15;}
.sb-sub {font-size:11.5px; color:#6B7785;}
.sb-label {font-size:10.5px; font-weight:700; letter-spacing:.08em; text-transform:uppercase; color:#8A94A3;
           margin:14px 2px 6px; line-height:1.4; display:block;}
section[data-testid="stSidebar"] [data-testid="stElementContainer"]:has([data-testid="stRadio"]),
section[data-testid="stSidebar"] [data-testid="stRadio"],
section[data-testid="stSidebar"] [data-testid="stRadio"] > div {width:100% !important;}
section[data-testid="stSidebar"] div[role="radiogroup"] {gap:1px !important; width:100%; align-items:stretch !important;}
section[data-testid="stSidebar"] div[role="radiogroup"] > div {width:100%; margin:0 !important; padding:0 !important;}
section[data-testid="stSidebar"] div[role="radiogroup"] label {display:flex; width:100%; margin:0 !important;
    padding:5px 10px !important; border-radius:8px; cursor:pointer; border-left:3px solid transparent;}
section[data-testid="stSidebar"] div[role="radiogroup"] label div:has(> [data-testid="stMarkdownContainer"]) > div:not([data-testid="stMarkdownContainer"]),
section[data-testid="stSidebar"] div[role="radiogroup"] label > div:first-child:not(:has([data-testid="stMarkdownContainer"])) {display:none;}
section[data-testid="stSidebar"] div[role="radiogroup"] label p {font-size:14px; color:#38434F; margin:0;}
section[data-testid="stSidebar"] div[role="radiogroup"] label:hover {background:#EAF1FB;}
section[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) {background:#E1ECFA; border-left-color:#0A66C2;}
section[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) p {color:#0A66C2; font-weight:600;}
.sb-card {margin-bottom:10px; background:#fff; border:1px solid #E3E8EF; border-radius:10px; padding:10px 12px;}
.sb-card-top {display:flex; justify-content:space-between; font-size:12.5px; color:#38434F;}
.sb-chips {display:flex; flex-wrap:wrap; gap:4px; margin-top:8px;}
.sb-chip {font-size:11px; padding:2px 8px; border-radius:999px; border:1px solid #E3E8EF; color:#8A94A3; background:#F7F9FC;}
.sb-chip.on {color:#057642; border-color:#BFE3CC; background:#EEF8F1;}
.sb-chip.warn {color:#9A5B00; border-color:#F3D19C; background:#FFF6E5;}
.sb-foot {font-size:11px; color:#8A94A3; text-align:center; margin-top:4px;}
.lpa-table {width:100%; border-collapse:collapse; font-size:0.85rem;}
.lpa-table th {background:#F3F6F9; text-align:left; padding:6px 8px; position:sticky; top:0;}
.lpa-table td {padding:5px 8px; border-top:1px solid #EEF1F4;}
/* ---------- auth screen ---------- */
.lpa-auth {max-width:460px; margin:6vh auto 0 auto;}
</style>
"""


def apply() -> None:
    """Inject CSS and set Plotly defaults (call once per run)."""
    st.markdown(CSS, unsafe_allow_html=True)
    px.defaults.color_discrete_sequence = PALETTE
    px.defaults.template = "plotly_white"
    pio.templates.default = "plotly_white"
