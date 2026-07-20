"""
frontend/pages/chat_page.py — ChatGPT-like chat interface.

Features:
  • Conversation memory display
  • Typing animation while AI responds
  • Source citations (expandable)
  • Confidence score indicator
  • 👍👎 feedback buttons per message
  • Follow-up question chips
  • Export conversation as PDF
  • New conversation button
"""

import time
from datetime import datetime
from typing import Optional

import requests
import streamlit as st


def _api(path: str, api_url: str) -> str:
    return f"{api_url}/api/v1{path}"


def _headers(token: Optional[str]) -> dict:
    if token:
        return {"Authorization": f"Bearer {token}"}
    return {}


def _send_message(
    api_url: str,
    message: str,
    conversation_id: Optional[str],
    session_token: str,
    token: Optional[str],
) -> dict:
    """Call the chat API and return the parsed response dict."""
    payload = {
        "message": message,
        "conversation_id": conversation_id,
        "session_token": session_token,
        "use_rag": True,
        "stream": False,
    }
    resp = requests.post(
        _api("/chat/", api_url),
        json=payload,
        headers=_headers(token),
        timeout=60,
    )
    resp.raise_for_status()
    return resp.json()


def _submit_feedback(api_url: str, message_id: str, rating: str, token: Optional[str]):
    try:
        requests.post(
            _api("/chat/feedback", api_url),
            json={"message_id": message_id, "rating": rating},
            headers=_headers(token),
            timeout=10,
        )
    except Exception:
        pass  # Feedback failure is non-critical


def _export_pdf(messages: list) -> bytes:
    """Generate a PDF client-side using the pdf_export utility."""
    import sys, os
    sys.path.insert(0, os.path.abspath("."))
    from utils.pdf_export import export_conversation_pdf
    return export_conversation_pdf(
        messages=messages,
        conversation_title="AI Support Conversation",
        username=st.session_state.get("user", {}).get("username", "Anonymous"),
    )


# ─── Render ───────────────────────────────────────────────────────────────────
def render_chat(api_url: str):
    # ── Header ────────────────────────────────────────────────────────────────
    col_title, col_new, col_export = st.columns([5, 1, 1])
    with col_title:
        st.markdown("## 💬 AI Customer Support")
    with col_new:
        if st.button("🆕 New", use_container_width=True, help="Start a new conversation"):
            st.session_state.messages = []
            st.session_state.conversation_id = None
            st.rerun()
    with col_export:
        if st.session_state.messages and st.button(
            "📄 PDF", use_container_width=True, help="Export chat as PDF"
        ):
            try:
                pdf_bytes = _export_pdf(st.session_state.messages)
                st.download_button(
                    "⬇ Download",
                    data=pdf_bytes,
                    file_name=f"chat_{datetime.now():%Y%m%d_%H%M}.pdf",
                    mime="application/pdf",
                )
            except Exception as e:
                st.error(f"PDF export failed: {e}")

    st.divider()

    # ── Chat history ──────────────────────────────────────────────────────────
    chat_container = st.container()
    with chat_container:
        if not st.session_state.messages:
            st.markdown(
                """
                <div style="text-align:center; padding: 3rem 0; color:#888;">
                    <div style="font-size:3rem;">🤖</div>
                    <div style="font-size:1.1rem; margin-top:0.5rem;">
                        Hi! I'm your AI support assistant.
                    </div>
                    <div style="font-size:0.9rem; margin-top:0.25rem;">
                        Ask me anything about our products and services.
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        else:
            for i, msg in enumerate(st.session_state.messages):
                _render_message(msg, i, api_url)

    # ── Follow-up suggestions ─────────────────────────────────────────────────
    last_msg = st.session_state.messages[-1] if st.session_state.messages else None
    if last_msg and last_msg.get("role") == "assistant":
        follow_ups = last_msg.get("follow_up_questions", [])
        if follow_ups:
            st.markdown("**Suggested follow-ups:**")
            cols = st.columns(len(follow_ups))
            for j, q in enumerate(follow_ups):
                with cols[j]:
                    if st.button(q, use_container_width=True, key=f"followup_{j}"):
                        _handle_send(api_url, q)
                        st.rerun()

    st.divider()

    # ── Input area ────────────────────────────────────────────────────────────
    with st.form("chat_form", clear_on_submit=True):
        col_input, col_send = st.columns([9, 1])
        with col_input:
            user_input = st.text_input(
                "Message",
                placeholder="Ask me anything…",
                label_visibility="collapsed",
                key="user_input_field",
            )
        with col_send:
            submitted = st.form_submit_button("Send ➤", use_container_width=True)

    if submitted and user_input.strip():
        _handle_send(api_url, user_input.strip())
        st.rerun()


def _handle_send(api_url: str, message: str):
    """Append user message, call API, append assistant response."""
    token = st.session_state.get("token")
    session_token = st.session_state.get("session_token", "")

    # Append user message immediately
    st.session_state.messages.append(
        {
            "role": "user",
            "content": message,
            "created_at": datetime.now().strftime("%H:%M"),
        }
    )

    # Call API with typing indicator
    with st.spinner("🤖 Thinking…"):
        try:
            result = _send_message(
                api_url=api_url,
                message=message,
                conversation_id=st.session_state.conversation_id,
                session_token=session_token,
                token=token,
            )
            st.session_state.conversation_id = result.get("conversation_id")
            st.session_state.messages.append(
                {
                    "role": "assistant",
                    "message_id": result.get("message_id"),
                    "content": result.get("response", ""),
                    "sources": result.get("sources", []),
                    "confidence_score": result.get("confidence_score", 0),
                    "response_time_ms": result.get("response_time_ms", 0),
                    "follow_up_questions": result.get("follow_up_questions", []),
                    "feedback": None,
                    "created_at": datetime.now().strftime("%H:%M"),
                }
            )
        except requests.exceptions.ConnectionError:
            st.error("❌ Cannot connect to the API. Is the backend running?")
        except Exception as exc:
            st.error(f"❌ Error: {exc}")


def _render_message(msg: dict, idx: int, api_url: str):
    """Render a single chat message bubble with metadata."""
    role = msg["role"]
    content = msg["content"]
    ts = msg.get("created_at", "")

    if role == "user":
        st.markdown(
            f"""
            <div class="user-bubble">
                <div style="font-size:0.75rem; opacity:0.7; margin-bottom:4px;">
                    You · {ts}
                </div>
                {content}
            </div>
            <div style="clear:both;"></div>
            """,
            unsafe_allow_html=True,
        )
    elif role == "assistant":
        confidence = msg.get("confidence_score", 0)
        rt_ms = msg.get("response_time_ms", 0)
        sources = msg.get("sources", [])
        message_id = msg.get("message_id")

        # Confidence colour
        if confidence >= 0.7:
            conf_color = "#4caf50"
            conf_label = "High"
        elif confidence >= 0.4:
            conf_color = "#ff9800"
            conf_label = "Medium"
        else:
            conf_color = "#f44336"
            conf_label = "Low"

        st.markdown(
            f"""
            <div class="assistant-bubble">
                <div style="display:flex; justify-content:space-between;
                            font-size:0.75rem; opacity:0.7; margin-bottom:6px;">
                    <span>🤖 Assistant · {ts}</span>
                    <span style="color:{conf_color};">
                        ● {conf_label} confidence · {rt_ms}ms
                    </span>
                </div>
                {content}
            </div>
            <div style="clear:both;"></div>
            """,
            unsafe_allow_html=True,
        )

        # Sources
        if sources:
            with st.expander(f"📚 {len(sources)} source(s) used", expanded=False):
                for src in sources:
                    score_pct = int(src.get("similarity_score", 0) * 100)
                    st.markdown(
                        f"**{src.get('filename', '')}** "
                        f"<span class='source-badge'>{score_pct}% match</span>",
                        unsafe_allow_html=True,
                    )
                    st.caption(src.get("content_snippet", "")[:300])
                    st.divider()

        # Feedback buttons
        feedback_state = msg.get("feedback")
        token = st.session_state.get("token")
        if message_id and feedback_state is None:
            fb_col1, fb_col2, fb_col3 = st.columns([1, 1, 8])
            with fb_col1:
                if st.button("👍", key=f"pos_{idx}_{message_id}", help="Helpful"):
                    _submit_feedback(api_url, message_id, "positive", token)
                    st.session_state.messages[idx]["feedback"] = "positive"
                    st.toast("Thanks for the feedback! 😊")
            with fb_col2:
                if st.button("👎", key=f"neg_{idx}_{message_id}", help="Not helpful"):
                    _submit_feedback(api_url, message_id, "negative", token)
                    st.session_state.messages[idx]["feedback"] = "negative"
                    st.toast("Thanks, we'll improve! 🙏")
        elif feedback_state == "positive":
            st.caption("👍 You found this helpful")
        elif feedback_state == "negative":
            st.caption("👎 Feedback recorded")
