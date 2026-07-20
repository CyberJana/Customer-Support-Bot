"""
frontend/pages/analytics_page.py — Analytics dashboard for admins.

Displays:
  • KPI metrics (messages, conversations, users, response time)
  • Feedback satisfaction score
  • Daily activity chart (line)
  • Response time trend
  • Popular FAQs table
  • Top categories pie chart
"""

import requests
import streamlit as st


def _api(path: str, api_url: str) -> str:
    return f"{api_url}/api/v1{path}"


def _headers(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


def render_analytics(api_url: str):
    st.markdown("## 📊 Analytics Dashboard")
    st.divider()

    token = st.session_state.get("token", "")

    with st.spinner("Loading analytics…"):
        try:
            resp = requests.get(
                _api("/analytics/summary", api_url),
                headers=_headers(token),
                timeout=30,
            )
            if resp.status_code != 200:
                st.error(f"Could not load analytics: {resp.json().get('detail')}")
                return
            data = resp.json()
        except requests.exceptions.ConnectionError:
            st.error("❌ Cannot connect to API. Make sure the backend is running.")
            return
        except Exception as e:
            st.error(f"Error: {e}")
            return

    # ── KPI Cards ─────────────────────────────────────────────────────────────
    col1, col2, col3, col4, col5 = st.columns(5)
    metrics = [
        ("💬", "Conversations", data["total_conversations"]),
        ("📨", "Messages", data["total_messages"]),
        ("👥", "Users", data["total_users"]),
        ("📁", "Documents", data["total_documents"]),
        ("⚡", "Avg Response", f"{data['avg_response_time_ms']:.0f}ms"),
    ]
    for col, (icon, label, value) in zip(
        [col1, col2, col3, col4, col5], metrics
    ):
        with col:
            st.markdown(
                f"""
                <div class="metric-card">
                    <div style="font-size:1.5rem;">{icon}</div>
                    <div class="metric-value">{value}</div>
                    <div class="metric-label">{label}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    st.markdown("")

    # ── Satisfaction Score ─────────────────────────────────────────────────────
    pos_pct = data["positive_feedback_pct"]
    neg_pct = data["negative_feedback_pct"]
    col_sat1, col_sat2 = st.columns(2)
    with col_sat1:
        st.metric("👍 Positive Feedback", f"{pos_pct:.1f}%")
        st.progress(min(pos_pct / 100, 1.0))
    with col_sat2:
        st.metric("👎 Negative Feedback", f"{neg_pct:.1f}%")
        st.progress(min(neg_pct / 100, 1.0))

    st.divider()

    # ── Daily Activity Chart ───────────────────────────────────────────────────
    import pandas as pd
    import plotly.graph_objects as go
    from plotly.subplots import make_subplots

    daily = data.get("daily_stats", [])
    if daily:
        df = pd.DataFrame(daily)
        df["date"] = pd.to_datetime(df["date"])

        # Messages + Conversations dual-axis
        fig1 = make_subplots(specs=[[{"secondary_y": True}]])
        fig1.add_trace(
            go.Bar(x=df["date"], y=df["messages"], name="Messages", marker_color="#4fc3f7"),
            secondary_y=False,
        )
        fig1.add_trace(
            go.Scatter(
                x=df["date"],
                y=df["conversations"],
                name="Conversations",
                line=dict(color="#ab47bc", width=2),
                mode="lines+markers",
            ),
            secondary_y=True,
        )
        fig1.update_layout(
            title="📈 Daily Activity",
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            font=dict(color="#aaa"),
            height=300,
            margin=dict(l=0, r=0, t=40, b=0),
            legend=dict(orientation="h", yanchor="bottom", y=1.02),
        )
        fig1.update_xaxes(showgrid=False)
        fig1.update_yaxes(showgrid=True, gridcolor="rgba(128,128,128,0.1)")
        st.plotly_chart(fig1, use_container_width=True)

        # Response time trend
        fig2 = go.Figure()
        fig2.add_trace(
            go.Scatter(
                x=df["date"],
                y=df["avg_response_time_ms"],
                fill="tozeroy",
                name="Avg Response Time (ms)",
                line=dict(color="#66bb6a", width=2),
                fillcolor="rgba(102,187,106,0.15)",
            )
        )
        fig2.update_layout(
            title="⚡ Average Response Time",
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            font=dict(color="#aaa"),
            height=250,
            margin=dict(l=0, r=0, t=40, b=0),
        )
        fig2.update_xaxes(showgrid=False)
        fig2.update_yaxes(showgrid=True, gridcolor="rgba(128,128,128,0.1)")
        st.plotly_chart(fig2, use_container_width=True)

        # Feedback over time
        fig3 = go.Figure()
        fig3.add_trace(
            go.Bar(x=df["date"], y=df["positive_feedback"], name="👍 Positive", marker_color="#4caf50")
        )
        fig3.add_trace(
            go.Bar(x=df["date"], y=df["negative_feedback"], name="👎 Negative", marker_color="#f44336")
        )
        fig3.update_layout(
            barmode="group",
            title="💬 Daily Feedback",
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            font=dict(color="#aaa"),
            height=250,
            margin=dict(l=0, r=0, t=40, b=0),
        )
        st.plotly_chart(fig3, use_container_width=True)
    else:
        st.info("No daily data available yet. Start chatting to generate analytics!")

    st.divider()
    col_left, col_right = st.columns(2)

    # ── Top Categories ─────────────────────────────────────────────────────────
    with col_left:
        cats = data.get("top_categories", [])
        if cats:
            import plotly.express as px
            df_cats = pd.DataFrame(cats)
            fig_pie = px.pie(
                df_cats,
                names="category",
                values="count",
                title="📂 FAQ Categories",
                hole=0.4,
            )
            fig_pie.update_layout(
                paper_bgcolor="rgba(0,0,0,0)",
                font=dict(color="#aaa"),
                height=280,
                margin=dict(l=0, r=0, t=40, b=0),
            )
            st.plotly_chart(fig_pie, use_container_width=True)

    # ── Popular FAQs ───────────────────────────────────────────────────────────
    with col_right:
        faqs = data.get("popular_faqs", [])
        if faqs:
            st.markdown("### 🔥 Popular FAQs")
            for faq in faqs:
                st.markdown(
                    f"- **{faq['question'][:60]}…**  "
                    f"<span style='color:#888;'>({faq['view_count']} views)</span>",
                    unsafe_allow_html=True,
                )
