"""
frontend/pages/admin_page.py — Admin dashboard.

Sections:
  • Knowledge base document upload & management
  • Vector index controls (rebuild, stats)
  • FAQ management
  • User list
"""

from typing import Optional

import requests
import streamlit as st


def _api(path: str, api_url: str) -> str:
    return f"{api_url}/api/v1{path}"


def _headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def render_admin(api_url: str):
    token = st.session_state.get("token", "")
    st.markdown("## 🛠 Admin Dashboard")
    st.divider()

    tab_docs, tab_faqs, tab_users, tab_index = st.tabs(
        ["📁 Documents", "❓ FAQs", "👥 Users", "🔧 Vector Index"]
    )

    # ── DOCUMENTS ──────────────────────────────────────────────────────────────
    with tab_docs:
        st.markdown("### Upload Knowledge Base Document")
        with st.form("upload_form"):
            file = st.file_uploader(
                "Choose a file (PDF, DOCX, TXT, MD)",
                type=["pdf", "docx", "txt", "md"],
            )
            col1, col2 = st.columns(2)
            with col1:
                description = st.text_area("Description (optional)", height=80)
            with col2:
                category = st.selectbox(
                    "Category",
                    ["", "Product", "Policy", "Technical", "FAQ", "Other"],
                )
            submitted = st.form_submit_button("⬆ Upload & Index", use_container_width=True)

        if submitted and file:
            with st.spinner(f"Uploading and indexing '{file.name}'…"):
                try:
                    resp = requests.post(
                        _api("/documents/upload", api_url),
                        files={"file": (file.name, file.getvalue(), file.type)},
                        data={"description": description, "category": category or ""},
                        headers=_headers(token),
                        timeout=120,
                    )
                    if resp.status_code == 201:
                        doc = resp.json()
                        st.success(
                            f"✅ '{doc['original_name']}' uploaded! "
                            f"{doc['chunk_count']} chunks indexed."
                        )
                    else:
                        st.error(f"Upload failed: {resp.json().get('detail')}")
                except Exception as e:
                    st.error(f"Error: {e}")

        st.markdown("### Knowledge Base Documents")
        try:
            resp = requests.get(
                _api("/documents/", api_url), headers=_headers(token), timeout=10
            )
            if resp.status_code == 200:
                docs = resp.json()
                if not docs:
                    st.info("No documents uploaded yet.")
                else:
                    for doc in docs:
                        with st.expander(
                            f"📄 {doc['original_name']} · {doc['file_type'].upper()} · "
                            f"{doc['chunk_count']} chunks",
                            expanded=False,
                        ):
                            col_a, col_b, col_c = st.columns([2, 2, 1])
                            with col_a:
                                st.write(f"**Category:** {doc.get('category') or '—'}")
                                st.write(f"**Description:** {doc.get('description') or '—'}")
                            with col_b:
                                size_kb = doc["file_size_bytes"] // 1024
                                st.write(f"**Size:** {size_kb} KB")
                                st.write(f"**Indexed:** {'✅' if doc['is_indexed'] else '❌'}")
                            with col_c:
                                if st.button(
                                    "🗑 Delete", key=f"del_{doc['id']}", type="secondary"
                                ):
                                    dr = requests.delete(
                                        _api(f"/documents/{doc['id']}", api_url),
                                        headers=_headers(token),
                                        timeout=30,
                                    )
                                    if dr.status_code == 204:
                                        st.success("Deleted!")
                                        st.rerun()
                                if st.button(
                                    "🔄 Re-index", key=f"reindex_{doc['id']}"
                                ):
                                    rr = requests.post(
                                        _api(f"/documents/{doc['id']}/reindex", api_url),
                                        headers=_headers(token),
                                        timeout=120,
                                    )
                                    if rr.status_code == 200:
                                        st.success("Re-indexed!")
                                        st.rerun()
        except Exception as e:
            st.error(f"Could not load documents: {e}")

    # ── FAQs ───────────────────────────────────────────────────────────────────
    with tab_faqs:
        st.markdown("### Add FAQ")
        with st.form("faq_form"):
            faq_q = st.text_area("Question", height=80)
            faq_a = st.text_area("Answer", height=120)
            col1, col2 = st.columns(2)
            with col1:
                faq_cat = st.text_input("Category")
            with col2:
                faq_tags = st.text_input("Tags (comma-separated)")
            if st.form_submit_button("➕ Create FAQ", use_container_width=True):
                if faq_q and faq_a:
                    resp = requests.post(
                        _api("/faq/", api_url),
                        json={
                            "question": faq_q,
                            "answer": faq_a,
                            "category": faq_cat or None,
                            "tags": faq_tags or None,
                        },
                        headers=_headers(token),
                        timeout=10,
                    )
                    if resp.status_code == 201:
                        st.success("FAQ created!")
                        st.rerun()
                    else:
                        st.error(resp.json().get("detail"))

        st.markdown("### Existing FAQs")
        try:
            resp = requests.get(
                _api("/faq/", api_url), headers=_headers(token), timeout=10
            )
            faqs = resp.json() if resp.status_code == 200 else []
        except Exception:
            faqs = []

        for faq in faqs:
            with st.expander(faq["question"][:80]):
                st.write(faq["answer"])
                st.caption(
                    f"Category: {faq.get('category') or '—'} · "
                    f"Views: {faq['view_count']} · "
                    f"{'✅ Active' if faq['is_active'] else '❌ Inactive'}"
                )
                if st.button("🗑 Delete FAQ", key=f"delfaq_{faq['id']}"):
                    requests.delete(
                        _api(f"/faq/{faq['id']}", api_url),
                        headers=_headers(token),
                        timeout=10,
                    )
                    st.rerun()

    # ── USERS ──────────────────────────────────────────────────────────────────
    with tab_users:
        st.markdown("### Registered Users")
        try:
            resp = requests.get(
                _api("/auth/users", api_url), headers=_headers(token), timeout=10
            )
            if resp.status_code == 200:
                users = resp.json()
                import pandas as pd
                df = pd.DataFrame(users)[["username", "email", "role", "is_active", "created_at", "last_login"]]
                st.dataframe(df, use_container_width=True)
            else:
                st.info("User listing requires admin API support.")
        except Exception as e:
            st.warning(f"Could not load users: {e}")

    # ── VECTOR INDEX ───────────────────────────────────────────────────────────
    with tab_index:
        st.markdown("### Vector Index Management")

        # Stats
        try:
            stats_resp = requests.get(
                _api("/documents/stats", api_url), headers=_headers(token), timeout=10
            )
            if stats_resp.status_code == 200:
                stats = stats_resp.json()
                col1, col2, col3 = st.columns(3)
                col1.metric("Collection", stats.get("collection", "—"))
                col2.metric("Total Vectors", stats.get("vector_count", 0))
                col3.metric("Persist Dir", stats.get("persist_dir", "—"))
        except Exception:
            st.info("Start the backend to view index stats.")

        st.divider()
        st.warning(
            "⚠️ Rebuilding the index will delete all existing vectors and "
            "re-chunk every uploaded document. This may take several minutes."
        )
        if st.button("🔄 Rebuild Entire Index", type="primary"):
            with st.spinner("Rebuilding… please wait."):
                try:
                    r = requests.post(
                        _api("/documents/rebuild", api_url),
                        headers=_headers(token),
                        timeout=300,
                    )
                    if r.status_code == 200:
                        data = r.json()
                        st.success(
                            f"✅ Rebuild complete! {data.get('total_chunks', 0)} chunks indexed."
                        )
                    else:
                        st.error(r.json().get("detail"))
                except Exception as e:
                    st.error(f"Rebuild failed: {e}")

        # Semantic search test panel
        st.markdown("### 🔍 Test Semantic Search")
        test_query = st.text_input("Enter a test query:")
        if test_query:
            try:
                sr = requests.get(
                    _api("/documents/search", api_url),
                    params={"query": test_query, "top_k": 5},
                    headers=_headers(token),
                    timeout=15,
                )
                if sr.status_code == 200:
                    results = sr.json().get("results", [])
                    if results:
                        for r in results:
                            with st.expander(
                                f"📄 {r['metadata'].get('filename', '')} · "
                                f"{r['similarity_score']:.0%} match"
                            ):
                                st.caption(r["content"][:400])
                    else:
                        st.info("No results found for that query.")
            except Exception as e:
                st.error(f"Search failed: {e}")
