"""
analytics.py — Analytics Dashboard with Plotly charts.
Persistent analytics are stored in st.session_state across reruns.
"""

from __future__ import annotations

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
    total = len(records)
    tokens = sum(r.get("response_tokens", 0) for r in records)
    cost = sum(r.get("cost_usd", 0) for r in records)
    avg_lat = sum(r.get("latency_ms", 0) for r in records) / total if total else 0
    pos_fb = sum(1 for r in records if r.get("feedback") == "positive")
    neg_fb = sum(1 for r in records if r.get("feedback") == "negative")

    # KPI row
    c1, c2, c3, c4, c5, c6 = st.columns(6)
    c1.metric("Queries", total)
    c2.metric("Tokens", f"{tokens:,}")
    c3.metric("Est. Cost", f"${cost:.4f}")
    c4.metric("Avg Latency", f"{avg_lat:.0f} ms")
    c5.metric("👍 Positive", pos_fb)
    c6.metric("👎 Negative", neg_fb)

    if not records:
        st.info("No queries yet. Start chatting to generate analytics!")
        _empty_placeholder()
        return

    if not PLOTLY_OK:
        st.warning("Plotly not available — install plotly and pandas for charts.")
        _render_table(records)
        return

    df = pd.DataFrame(records)
    df["timestamp"] = pd.to_datetime(df["timestamp"])
    df["date"] = df["timestamp"].dt.date

    # Row 1: Query volume + Model distribution
    r1c1, r1c2 = st.columns(2)

    with r1c1:
        st.subheader("📈 Daily Query Volume")
        daily = df.groupby("date").size().reset_index(name="queries")
        fig = px.line(daily, x="date", y="queries", markers=True,
                      labels={"date": "Date", "queries": "Queries"},
                      color_discrete_sequence=["#6C63FF"])
        _dark_layout(fig, 280)
        st.plotly_chart(fig, use_container_width=True)

    with r1c2:
        st.subheader("🍕 Model Distribution")
        mc = df["model_id"].value_counts().reset_index()
        mc.columns = ["model", "count"]
        fig2 = px.pie(mc, names="model", values="count", hole=0.45)
        _dark_layout(fig2, 280)
        st.plotly_chart(fig2, use_container_width=True)

    # Row 2: Token usage + Mode usage
    r2c1, r2c2 = st.columns(2)

    with r2c1:
        st.subheader("🪙 Token Usage")
        if "response_tokens" in df.columns:
            td = df.groupby("date")["response_tokens"].sum().reset_index()
            fig3 = px.bar(td, x="date", y="response_tokens",
                          labels={"date": "Date", "response_tokens": "Tokens"},
                          color_discrete_sequence=["#8B5CF6"])
            _dark_layout(fig3, 250)
            st.plotly_chart(fig3, use_container_width=True)

    with r2c2:
        st.subheader("🔄 Mode Distribution")
        if "mode" in df.columns:
            mc2 = df["mode"].value_counts().reset_index()
            mc2.columns = ["mode", "count"]
            fig4 = px.bar(mc2, x="mode", y="count", color="mode",
                          color_discrete_sequence=px.colors.qualitative.Vivid)
            _dark_layout(fig4, 250)
            fig4.update_layout(showlegend=False)
            st.plotly_chart(fig4, use_container_width=True)

    # Row 3: Latency over time
    if len(df) > 1 and "latency_ms" in df.columns:
        st.subheader("⚡ Response Latency Over Time")
        fig5 = px.scatter(
            df.sort_values("timestamp"), x="timestamp", y="latency_ms",
            color="mode" if "mode" in df.columns else None,
            trendline="lowess",
            labels={"timestamp": "Time", "latency_ms": "Latency (ms)"},
        )
        _dark_layout(fig5, 220)
        st.plotly_chart(fig5, use_container_width=True)

    # Row 4: Provider breakdown + Cost trend
    r4c1, r4c2 = st.columns(2)

    with r4c1:
        st.subheader("🏷️ Provider Usage")
        if "provider" in df.columns:
            pc = df["provider"].value_counts().reset_index()
            pc.columns = ["provider", "count"]
            fig6 = px.pie(pc, names="provider", values="count", hole=0.3)
            _dark_layout(fig6, 220)
            st.plotly_chart(fig6, use_container_width=True)

    with r4c2:
        st.subheader("💵 Cumulative Cost (USD)")
        if "cost_usd" in df.columns:
            df_s = df.sort_values("timestamp").copy()
            df_s["cumcost"] = df_s["cost_usd"].cumsum()
            fig7 = px.line(df_s, x="timestamp", y="cumcost",
                           labels={"timestamp": "Time", "cumcost": "Cumulative $"},
                           color_discrete_sequence=["#F59E0B"])
            _dark_layout(fig7, 220)
            st.plotly_chart(fig7, use_container_width=True)

    # Feedback pie
    if pos_fb + neg_fb > 0:
        st.subheader("💬 Feedback Summary")
        fb_data = pd.DataFrame({"feedback": ["👍 Positive", "👎 Negative"], "count": [pos_fb, neg_fb]})
        fig8 = px.pie(fb_data, names="feedback", values="count",
                      color_discrete_sequence=["#22c55e", "#ef4444"], hole=0.4)
        _dark_layout(fig8, 200)
        col_fb, _ = st.columns([2, 3])
        with col_fb:
            st.plotly_chart(fig8, use_container_width=True)

    # Recent activity table
    st.subheader("🕐 Recent Activity (Last 20)")
    _render_table(records)

    # Export analytics
    if records:
        st.divider()
        col_e1, col_e2 = st.columns(2)
        with col_e1:
            csv_data = df.to_csv(index=False) if PLOTLY_OK else ""
            st.download_button("📥 Export CSV", data=csv_data,
                               file_name="analytics.csv", mime="text/csv")
        with col_e2:
            import json
            st.download_button("📥 Export JSON", data=json.dumps(records, indent=2),
                               file_name="analytics.json", mime="application/json")


def _dark_layout(fig, height=280):
    fig.update_layout(
        plot_bgcolor="rgba(0,0,0,0)",
        paper_bgcolor="rgba(0,0,0,0)",
        font_color="#FAFAFA",
        margin=dict(l=0, r=0, t=10, b=0),
        height=height,
    )


def _render_table(records):
    if not records:
        return
    recent = sorted(records, key=lambda r: r.get("timestamp", ""), reverse=True)[:20]
    rows = [{
        "Time": r.get("timestamp", "")[:16].replace("T", " "),
        "Query": (r.get("query", "")[:55] + "…") if len(r.get("query", "")) > 55 else r.get("query", ""),
        "Model": r.get("model_id", ""),
        "Mode": r.get("mode", ""),
        "Tokens": r.get("response_tokens", 0),
        "Cost $": f"{r.get('cost_usd', 0):.5f}",
        "Latency ms": int(r.get("latency_ms", 0)),
        "Feedback": r.get("feedback", ""),
    } for r in recent]
    try:
        import pandas as pd
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)
    except Exception:
        st.table(rows)


def _empty_placeholder():
    if not PLOTLY_OK:
        return
    import plotly.graph_objects as go
    fig = go.Figure()
    fig.add_annotation(
        text="Start chatting to see your analytics here",
        xref="paper", yref="paper", x=0.5, y=0.5,
        showarrow=False, font=dict(size=16, color="#555"),
    )
    _dark_layout(fig, 200)
    fig.update_xaxes(visible=False)
    fig.update_yaxes(visible=False)
    st.plotly_chart(fig, use_container_width=True)
