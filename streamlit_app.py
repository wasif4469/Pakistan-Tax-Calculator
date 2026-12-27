import re
from pathlib import Path
import streamlit as st
import streamlit.components.v1 as components

st.set_page_config(
    page_title="Pakistan Income Tax Calculator — FBR FY 2026–27 & FY 2025–26",
    page_icon="🇵🇰",
    layout="wide",
    initial_sidebar_state="collapsed",
)

# Remove Streamlit's default outer padding and header chrome so the web app
# renders full-bleed with identical spacing and styling to localhost:3000.
st.markdown(
    """
    <style>
      #MainMenu, header, footer { visibility: hidden; height: 0; }
      .stApp { background-color: #f4f7f6; }
      .block-container {
        padding: 0 !important;
        margin: 0 !important;
        max-width: 100% !important;
      }
      iframe {
        display: block;
        width: 100% !important;
        border: none !important;
      }
    </style>
    """,
    unsafe_allow_html=True,
)

ROOT = Path(__file__).parent


def strip_module_syntax(js_code: str) -> str:
    """Convert ES module imports/exports into plain inline script declarations."""
    js_code = re.sub(r"^\s*import\s+.*?;\s*$", "", js_code, flags=re.MULTILINE)
    js_code = re.sub(r"^\s*export\s+(?=(const|let|var|function)\b)", "", js_code, flags=re.MULTILINE)
    return js_code


@st.cache_data
def build_standalone_html() -> str:
    html_src = (ROOT / "index.html").read_text(encoding="utf-8")
    css_src = (ROOT / "styles.css").read_text(encoding="utf-8")
    slabs_js = strip_module_syntax((ROOT / "src" / "data" / "fbrSlabs.js").read_text(encoding="utf-8"))
    engine_js = strip_module_syntax((ROOT / "src" / "taxEngine.js").read_text(encoding="utf-8"))
    app_js = strip_module_syntax((ROOT / "src" / "app.js").read_text(encoding="utf-8"))

    inline_bundle = f"<script>\n{slabs_js}\n{engine_js}\n{app_js}\n</script>"

    html_src = html_src.replace(
        '<link rel="stylesheet" href="./styles.css" />',
        f"<style>\n{css_src}\n</style>",
    )
    html_src = html_src.replace(
        '<script type="module" src="./src/app.js"></script>',
        inline_bundle,
    )
    return html_src


components.html(build_standalone_html(), height=1450, scrolling=True)
