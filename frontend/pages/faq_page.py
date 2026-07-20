"""
frontend/pages/faq_page.py — Browse and search Frequently Asked Questions.
"""

from typing import Optional

import requests
import streamlit as st


def _api(path: str, api_url: str) -> str:
    return f"{api_url}/api/v1{path}"


def render_faq(api_url: str):
    st.markdown("## ❓ Frequently Asked Questions")
    st.divider()

    # ── Search bar ────────────────────────────────────────────────────────────
    search_query = st.text_input(
        "🔍 Search FAQs",
        placeholder="Type keywords to search…",
        key="faq_search",
    )

    # ── Category filter ───────────────────────────────────────────────────────
    try:
        if search_query:
            resp = requests.get(
                _api(f"/faq/search?query={search_query}", api_url), timeout=10
            )
        else:
            resp = requests.get(_api("/faq/", api_url), timeout=10)

        faqs = resp.json() if resp.status_code == 200 else []
    except Exception as e:
        st.error(f"Could not load FAQs: {e}")
        faqs = []

    if not faqs:
        if search_query:
            st.info(f"No FAQs found for '{search_query}'.")
            st.markdown(
                """
                **Tip:** Can't find what you're looking for?
                Try asking in the 💬 Chat — our AI assistant can help!
                """
            )
        else:
            st.info("No FAQs available yet.")
        return

    # ── Category tabs ─────────────────────────────────────────────────────────
    categories = sorted({f.get("category") or "General" for f in faqs})

    if len(categories) > 1 and not search_query:
        selected_cat = st.selectbox("Filter by category:", ["All"] + categories)
        if selected_cat != "All":
            faqs = [f for f in faqs if (f.get("category") or "General") == selected_cat]

    st.caption(f"{len(faqs)} FAQ(s) found")
    st.divider()

    # ── FAQ list ──────────────────────────────────────────────────────────────
    for faq in faqs:
        category = faq.get("category") or "General"
        tags = faq.get("tags", "")
        view_count = faq.get("view_count", 0)

        with st.expander(f"❓ {faq['question']}"):
            st.markdown(faq["answer"])
            meta_parts = [f"📂 {category}"]
            if tags:
                meta_parts.append(f"🏷 {tags}")
            meta_parts.append(f"👁 {view_count} views")
            st.caption("  ·  ".join(meta_parts))

            # Ask AI button
            if st.button(
                "💬 Ask AI about this",
                key=f"ask_{faq['id']}",
                help="Opens the chat with this question pre-filled",
            ):
                st.session_state.page = "chat"
                st.session_state.prefill_question = faq["question"]
                st.rerun()

    st.divider()
    st.markdown(
        """
        <div style="text-align:center; color:#888; padding: 1rem;">
            Can't find what you need? <strong>💬 Chat with our AI assistant</strong>
            for instant personalised help!
        </div>
        """,
        unsafe_allow_html=True,
    )
