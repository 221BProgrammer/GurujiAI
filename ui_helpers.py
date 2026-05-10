"""
GuruAI - Shared UI Helpers
Provides a single function to inject the global style.css into any page.
Import and call load_global_css() at the top of every Streamlit page,
right after st.set_page_config(), so the theme is consistent app-wide.
"""

import os
import streamlit as st


def load_global_css() -> None:
    """
    Inject assets/style.css into the current Streamlit page.
    Searches for the CSS file relative to this module's location,
    so it works regardless of which page file calls it.
    """
    # Walk up from this file's directory to find assets/style.css
    base_dir = os.path.dirname(os.path.abspath(__file__))
    css_path = os.path.join(base_dir, "assets", "style.css")

    if os.path.exists(css_path):
        with open(css_path, "r", encoding="utf-8") as f:
            css = f.read()
        st.markdown(f"<style>{css}</style>", unsafe_allow_html=True)
    else:
        # Graceful fallback — warn in the sidebar, don't crash the page
        st.sidebar.warning(
            f"⚠️ style.css not found at `{css_path}`. "
            "Place it in the `assets/` folder next to app.py.",
            icon="🎨",
        )