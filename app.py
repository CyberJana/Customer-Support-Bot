"""
app.py — Streamlit multi-page application entrypoint.

Run with:
    streamlit run app.py

Pages:
    💬 Chat        — Main AI chat interface
    📁 Admin       — Document management (admin only)
    📊 Analytics   — Usage statistics (admin only)
    ❓ FAQ          — Browse frequently asked questions
"""

import streamlit as st

# ─── Page configuration ───────────────────────────────────────────────────────
st.set_page_config(
    page_title="AI Customer Support",
    page_icon="🤖",
    layout="wide",
    initial_sidebar_state="expanded",
    menu_items={
        "Get Help": "mailto:support@example.com",
        "About": "# AI Customer Support Assistant\nPowered by RAG + LLM",
    },
)

# ─── Session state defaults ───────────────────────────────────────────────────
if "authenticated" not in st.session_state:
    st.session_state.authenticated = False
if "user" not in st.session_state:
    st.session_state.user = None
if "token" not in st.session_state:
    st.session_state.token = None
if "conversation_id" not in st.session_state:
    st.session_state.conversation_id = None
if "messages" not in st.session_state:
    st.session_state.messages = []
if "dark_mode" not in st.session_state:
    st.session_state.dark_mode = False
if "session_token" not in st.session_state:
    import secrets
    st.session_state.session_token = secrets.token_hex(16)

# ─── Theme CSS ────────────────────────────────────────────────────────────────
def apply_theme():
    dark = st.session_state.dark_mode
    bg = "#1a1a2e" if dark else "#f0f4f8"
    card_bg = "#16213e" if dark else "#ffffff"
    text = "#e0e0e0" if dark else "#1a1a2e"
    accent = "#4fc3f7"

    st.markdown(
        f"""
        <style>
        /* ── Global ── */
        .stApp {{
            background-color: {bg};
            color: {text};
        }}
        section[data-testid="stSidebar"] {{
            background-color: {card_bg};
            border-right: 1px solid {"#2d2d44" if dark else "#e2e8f0"};
        }}
        /* ── Cards ── */
        .chat-card {{
            background: {card_bg};
            border-radius: 12px;
            padding: 1rem 1.25rem;
            margin-bottom: 0.75rem;
            box-shadow: 0 2px 8px rgba(0,0,0,{"0.3" if dark else "0.08"});
        }}
        /* ── User bubble ── */
        .user-bubble {{
            background: linear-gradient(135deg, #667eea, #764ba2);
            color: white;
            border-radius: 18px 18px 4px 18px;
            padding: 0.75rem 1rem;
            margin-left: 15%;
            margin-bottom: 0.5rem;
            max-width: 85%;
            float: right;
            clear: both;
        }}
        /* ── Assistant bubble ── */
        .assistant-bubble {{
            background: {card_bg};
            color: {text};
            border: 1px solid {"#2d2d44" if dark else "#e2e8f0"};
            border-radius: 18px 18px 18px 4px;
            padding: 0.75rem 1rem;
            margin-right: 15%;
            margin-bottom: 0.5rem;
            max-width: 85%;
            float: left;
            clear: both;
        }}
        /* ── Source badges ── */
        .source-badge {{
            display: inline-block;
            background: {"#2d2d44" if dark else "#e8f4ff"};
            color: {accent};
            border-radius: 12px;
            padding: 2px 10px;
            font-size: 0.75rem;
            margin: 2px;
        }}
        /* ── Confidence meter ── */
        .confidence-bar {{
            height: 4px;
            border-radius: 2px;
            background: linear-gradient(90deg, #f093fb, #f5576c, #4facfe);
        }}
        /* ── Metric cards ── */
        .metric-card {{
            background: {card_bg};
            border-radius: 12px;
            padding: 1.25rem;
            text-align: center;
            box-shadow: 0 2px 8px rgba(0,0,0,{"0.3" if dark else "0.08"});
        }}
        .metric-value {{
            font-size: 2rem;
            font-weight: 700;
            color: {accent};
        }}
        .metric-label {{
            font-size: 0.85rem;
            color: {"#aaa" if dark else "#666"};
        }}
        /* ── Typing animation ── */
        .typing-dots {{
            display: flex;
            gap: 4px;
            padding: 0.5rem;
        }}
        .typing-dots span {{
            width: 8px; height: 8px;
            background: {accent};
            border-radius: 50%;
            animation: bounce 1.2s infinite;
        }}
        .typing-dots span:nth-child(2) {{ animation-delay: 0.2s; }}
        .typing-dots span:nth-child(3) {{ animation-delay: 0.4s; }}
        @keyframes bounce {{
            0%, 80%, 100% {{ transform: translateY(0); }}
            40% {{ transform: translateY(-8px); }}
        }}
        /* ── Buttons ── */
        .stButton > button {{
            border-radius: 8px;
            font-weight: 500;
            transition: all 0.2s;
        }}
        .stButton > button:hover {{
            transform: translateY(-1px);
            box-shadow: 0 4px 12px rgba(0,0,0,0.15);
        }}
        /* ── Hide Streamlit branding ── */
        #MainMenu, footer {{ visibility: hidden; }}
        </style>
        """,
        unsafe_allow_html=True,
    )


apply_theme()

# ─── Sidebar ──────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown(
        """
        <div style="text-align:center; padding: 1rem 0;">
            <div style="font-size:2.5rem;">🤖</div>
            <div style="font-size:1.1rem; font-weight:700; color:#4fc3f7;">
                AI Support Assistant
            </div>
            <div style="font-size:0.75rem; color:#888; margin-top:4px;">
                Powered by RAG + LLM
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    st.divider()

    # ── Dark mode toggle ──
    col1, col2 = st.columns([3, 1])
    with col1:
        st.caption("🌙 Dark mode")
    with col2:
        if st.toggle("", value=st.session_state.dark_mode, key="dark_toggle"):
            st.session_state.dark_mode = True
            st.rerun()
        else:
            st.session_state.dark_mode = False

    st.divider()

    # ── Navigation ──
    st.markdown("**Navigation**")
    pages = {
        "💬 Chat": "chat",
        "❓ FAQ": "faq",
        "📁 Admin": "admin",
        "📊 Analytics": "analytics",
    }
    if "page" not in st.session_state:
        st.session_state.page = "chat"

    for label, key in pages.items():
        if st.session_state.user and st.session_state.user.get("role") == "admin":
            if st.button(label, use_container_width=True, key=f"nav_{key}"):
                st.session_state.page = key
                st.rerun()
        elif key in ("chat", "faq"):
            if st.button(label, use_container_width=True, key=f"nav_{key}"):
                st.session_state.page = key
                st.rerun()

    st.divider()

    # ── Auth section ──
    if st.session_state.authenticated:
        user = st.session_state.user
        st.markdown(
            f"✅ **{user.get('username', 'User')}**  \n"
            f"<small style='color:#888;'>{user.get('role', 'user').title()}</small>",
            unsafe_allow_html=True,
        )
        if st.button("🚪 Logout", use_container_width=True):
            for k in ["authenticated", "user", "token", "messages", "conversation_id"]:
                st.session_state[k] = (
                    False if k == "authenticated" else None if k != "messages" else []
                )
            st.rerun()
    else:
        st.markdown("🔒 **Not logged in**")
        st.caption("Login for conversation history & admin features.")
        with st.expander("🔑 Login"):
            api_url = st.text_input(
                "API URL", value="http://localhost:8000", key="api_url_input"
            )
            username_input = st.text_input("Username", key="login_username")
            password_input = st.text_input("Password", type="password", key="login_password")
            if st.button("Login", use_container_width=True, key="do_login"):
                import requests
                try:
                    resp = requests.post(
                        f"{api_url}/api/v1/auth/login",
                        data={"username": username_input, "password": password_input},
                        timeout=10,
                    )
                    if resp.status_code == 200:
                        data = resp.json()
                        st.session_state.authenticated = True
                        st.session_state.token = data["access_token"]
                        st.session_state.user = data["user"]
                        st.session_state.api_url = api_url
                        st.success("Logged in!")
                        st.rerun()
                    else:
                        st.error("Invalid credentials.")
                except Exception as e:
                    st.error(f"Cannot reach API: {e}")

    st.divider()
    st.caption("v1.0.0 · MIT License")

# ─── Render the selected page ─────────────────────────────────────────────────
API_URL = st.session_state.get("api_url", "http://localhost:8000")

page = st.session_state.get("page", "chat")

if page == "chat":
    from frontend.pages.chat_page import render_chat
    render_chat(API_URL)
elif page == "faq":
    from frontend.pages.faq_page import render_faq
    render_faq(API_URL)
elif page == "admin":
    if st.session_state.authenticated and st.session_state.user.get("role") == "admin":
        from frontend.pages.admin_page import render_admin
        render_admin(API_URL)
    else:
        st.warning("⛔ Admin access required. Please login with an admin account.")
elif page == "analytics":
    if st.session_state.authenticated and st.session_state.user.get("role") == "admin":
        from frontend.pages.analytics_page import render_analytics
        render_analytics(API_URL)
    else:
        st.warning("⛔ Admin access required.")
