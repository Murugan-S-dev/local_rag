"""
analytics.py — Analytics Dashboard rendering using Plotly.

Called by app.py to render the Analytics page.
All data comes from st.session_state["analytics"]["queries"].
"""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime, timedelta

import streamlit as st

try:
    import plotly.express as px
    import plotly.graph_objects as go
    import pandas as pd
    PLOTLY_OK = True
except ImportError:
    PLOTLY_OK = False


def render_analytics():
    st.header("📊 Analytics Dashboard")

    records = st.session_state.get("analytics", {}).get("queries", [])

    # Summary KPIs
    col1, col2, col3, col4 = st.columns(4)
    total_queries = len(records)
    total_tokens = sum(r.get("response_tokens", 0) for r in records)
    total_cost = sum(r.get("cost_usd", 0) for r in records)
    avg_latency = (
        sum(r.get("latency_ms", 0) for r in records) / total_queries
        if total_queries else 0
    )

    col1.metric("Total Queries", total_queries)
    col2.metric("Total Tokens", f"{total_tokens:,}")
    col3.metric("Est. Cost", f"${total_cost:.4f}")
    col4.metric("Avg Latency", f"{avg_latency:.0f} ms")

    if not records:
        st.info("No queries yet. Start chatting to generate analytics!")
        _render_empty_state()
        return

    if not PLOTLY_OK:
        st.warning("Plotly not installed — charts unavailable. Run `pip install plotly pandas`.")
        _render_table(records)
        return

    df = pd.DataFrame(records)
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    df["date"] = df["timestamp"].dt.date

    # Row 1: Usage trend + Model distribution
    col_left, col_right = st.columns(2)

    with col_left:
        st.subheader("📈 Daily Query Volume")
        daily = df.groupby("date").size().reset_index(name="queries")
        fig = px.line(
            daily, x="date", y="queries",
            markers=True,
            labels={"date": "Date", "queries": "Queries"},
        )
        fig.update_layout(
            plot_bgcolor="rgba(0,0,0,0)",
            paper_bgcolor="rgba(0,0,0,0)",
            font_color="#FAFAFA",
            margin=dict(l=0, r=0, t=10, b=0),
            height=280,
        )
        st.plotly_chart(fig, use_container_width=True)

    with col_right:
        st.subheader("🍕 Model Distribution")
        model_counts = df["model_id"].value_counts().reset_index()
        model_counts.columns = ["model", "count"]
        fig2 = px.pie(
            model_counts, names="model", values="count",
            hole=0.45,
        )
        fig2.update_layout(
            plot_bgcolor="rgba(0,0,0,0)",
            paper_bgcolor="rgba(0,0,0,0)",
            font_color="#FAFAFA",
            margin=dict(l=0, r=0, t=10, b=0),
            height=280,
            showlegend=True,
        )
        st.plotly_chart(fig2, use_container_width=True)

    # Row 2: Token usage + RAG mode distribution
    col3, col4 = st.columns(2)

    with col3:
        st.subheader("🪙 Token Usage Over Time")
        if "response_tokens" in df.columns:
            token_daily = df.groupby("date")["response_tokens"].sum().reset_index()
            fig3 = px.bar(
                token_daily, x="date", y="response_tokens",
                labels={"date": "Date", "response_tokens": "Tokens"},
                color_discrete_sequence=["#6C63FF"],
            )
            fig3.update_layout(
                plot_bgcolor="rgba(0,0,0,0)",
                paper_bgcolor="rgba(0,0,0,0)",
                font_color="#FAFAFA",
                margin=dict(l=0, r=0, t=10, b=0),
                height=260,
            )
            st.plotly_chart(fig3, use_container_width=True)

    with col4:
        st.subheader("🔄 Mode Usage")
        if "mode" in df.columns:
            mode_counts = df["mode"].value_counts().reset_index()
            mode_counts.columns = ["mode", "count"]
            fig4 = px.bar(
                mode_counts, x="mode", y="count",
                color="mode",
                labels={"mode": "Mode", "count": "Queries"},
            )
            fig4.update_layout(
                plot_bgcolor="rgba(0,0,0,0)",
                paper_bgcolor="rgba(0,0,0,0)",
                font_color="#FAFAFA",
                margin=dict(l=0, r=0, t=10, b=0),
                height=260,
                showlegend=False,
            )
            st.plotly_chart(fig4, use_container_width=True)

    # Latency chart
    st.subheader("⚡ Response Latency (ms)")
    if "latency_ms" in df.columns and len(df) > 1:
        fig5 = px.line(
            df.sort_values("timestamp"),
            x="timestamp", y="latency_ms",
            labels={"timestamp": "Time", "latency_ms": "Latency (ms)"},
            color_discrete_sequence=["#F59E0B"],
        )
        fig5.update_layout(
            plot_bgcolor="rgba(0,0,0,0)",
            paper_bgcolor="rgba(0,0,0,0)",
            font_color="#FAFAFA",
            margin=dict(l=0, r=0, t=10, b=0),
            height=220,
        )
        st.plotly_chart(fig5, use_container_width=True)

    # Recent activity table
    st.subheader("🕐 Recent Activity")
    _render_table(records)

    # Feedback summary
    feedback_records = [r for r in records if r.get("feedback")]
    if feedback_records:
        st.subheader("👍 Feedback Summary")
        positive = sum(1 for r in feedback_records if r["feedback"] == "positive")
        negative = len(feedback_records) - positive
        fc1, fc2, fc3 = st.columns(3)
        fc1.metric("Total Feedback", len(feedback_records))
        fc2.metric("👍 Positive", positive)
        fc3.metric("👎 Negative", negative)


def _render_table(records: list[dict]):
    if not records:
        return
    recent = sorted(records, key=lambda r: r.get("timestamp", ""), reverse=True)[:20]
    rows = []
    for r in recent:
        rows.append({
            "Time": r.get("timestamp", "")[:16].replace("T", " "),
            "Query": r.get("query", "")[:60] + ("…" if len(r.get("query", "")) > 60 else ""),
            "Model": r.get("model_id", ""),
            "Mode": r.get("mode", ""),
            "Tokens": r.get("response_tokens", 0),
            "Cost $": f"{r.get('cost_usd', 0):.5f}",
            "Latency ms": r.get("latency_ms", 0),
        })
    if rows:
        try:
            import pandas as pd
            st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
        except Exception:
            st.table(rows)


def _render_empty_state():
    if not PLOTLY_OK:
        return
    import plotly.graph_objects as go
    fig = go.Figure()
    fig.add_annotation(
        text="Start chatting to see your analytics here",
        xref="paper", yref="paper", x=0.5, y=0.5,
        showarrow=False, font=dict(size=16, color="#666"),
    )
    fig.update_layout(
        height=200,
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(0,0,0,0)",
        xaxis=dict(visible=False),
        yaxis=dict(visible=False),
    )
    st.plotly_chart(fig, use_container_width=True)
