"""Local read-only Streamlit UI for the Polymarket arbitrage detector.

Run with:
    streamlit run scripts/ui.py [-- --db data/polymarket.db]

Tabs:
  Dashboard — historical summary, edge distribution, top markets
  Live      — latest snapshot per market, auto-refreshes every 5 s
"""

import sys
import time
from pathlib import Path

import plotly.express as px
import streamlit as st

# Allow running from the repo root without installing the package.
sys.path.insert(0, str(Path(__file__).parent.parent / "src"))

from polymarket_arb import ui_queries  # noqa: E402

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

st.set_page_config(
    page_title="Polymarket Arb Monitor",
    page_icon="📈",
    layout="wide",
)

# ---------------------------------------------------------------------------
# Sidebar — DB path
# ---------------------------------------------------------------------------

with st.sidebar:
    st.title("Polymarket Arb")
    default_db = "data/polymarket.db"
    db_path = st.text_input("SQLite DB path", value=default_db)

    if not Path(db_path).exists():
        st.error(f"DB not found: {db_path}")
        st.stop()

    st.success(f"Connected: {db_path}")
    st.caption(f"Size: {Path(db_path).stat().st_size / 1024:.1f} KB")

# ---------------------------------------------------------------------------
# Cached data loaders (ttl=5 so Live tab stays fresh)
# ---------------------------------------------------------------------------


@st.cache_data(ttl=5)
def _summary(path: str) -> dict:
    return ui_queries.get_summary_stats(path)


@st.cache_data(ttl=5)
def _recent_opps(path: str, limit: int = 50) -> object:
    return ui_queries.get_recent_opportunities(path, limit)


@st.cache_data(ttl=30)
def _edge_dist(path: str) -> object:
    return ui_queries.get_edge_distribution(path)


@st.cache_data(ttl=30)
def _top_markets(path: str, n: int = 10) -> object:
    return ui_queries.get_top_markets_by_opportunity_count(path, n)


@st.cache_data(ttl=5)
def _latest_snapshots(path: str) -> object:
    return ui_queries.get_latest_snapshot_per_market(path)


@st.cache_data(ttl=5)
def _market_history(path: str, market_id: str) -> object:
    return ui_queries.get_market_history(path, market_id)


# ---------------------------------------------------------------------------
# Tabs
# ---------------------------------------------------------------------------

tab_dash, tab_live = st.tabs(["Dashboard", "Live"])

# ── Dashboard ──────────────────────────────────────────────────────────────
with tab_dash:
    stats = _summary(db_path)

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Markets tracked", stats["markets_tracked"])
    c2.metric("Snapshots", stats["snapshots_total"])
    c3.metric("Opportunities", stats["opportunities_total"])
    best = stats["best_edge_ever"]
    c4.metric("Best edge ever", f"{best:.4f}" if best is not None else "—")

    st.divider()

    # Recent opportunities table
    st.subheader("Recent opportunities")
    opps_df = _recent_opps(db_path)
    if opps_df.empty:
        st.info("No opportunities logged yet — run poll_loop.py to collect data.")
    else:
        display_cols = ["ts", "question", "sum_best_ask", "edge", "min_depth_shares"]
        styled = (
            opps_df[display_cols]
            .style.format(
                {
                    "sum_best_ask": "{:.4f}",
                    "edge": "{:.4f}",
                    "min_depth_shares": "{:.1f}",
                }
            )
            .applymap(
                lambda v: "background-color: #d4edda" if isinstance(v, float) and v > 0 else "",
                subset=["edge"],
            )
        )
        st.dataframe(styled, use_container_width=True)

    st.divider()

    col_left, col_right = st.columns(2)

    with col_left:
        st.subheader("Σask distribution (all snapshots)")
        dist_df = _edge_dist(db_path)
        if dist_df.empty:
            st.info("No snapshots yet.")
        else:
            fig = px.histogram(
                dist_df,
                x="sum_best_ask",
                nbins=40,
                labels={"sum_best_ask": "Σ best ask"},
                template="simple_white",
            )
            fig.add_vline(x=1.0, line_dash="dash", line_color="red", annotation_text="1.00")
            st.plotly_chart(fig, use_container_width=True)

    with col_right:
        st.subheader("Top markets by opportunity count")
        top_df = _top_markets(db_path)
        if top_df.empty:
            st.info("No opportunities yet.")
        else:
            fig2 = px.bar(
                top_df,
                x="opp_count",
                y="question",
                orientation="h",
                labels={"opp_count": "# opportunities", "question": ""},
                template="simple_white",
            )
            fig2.update_layout(yaxis={"categoryorder": "total ascending"})
            st.plotly_chart(fig2, use_container_width=True)

# ── Live ───────────────────────────────────────────────────────────────────
with tab_live:
    st.subheader("Latest snapshot per market")
    st.caption("Auto-refreshes every 5 seconds.")

    auto_refresh = st.toggle("Auto-refresh", value=True)

    snap_df = _latest_snapshots(db_path)

    if snap_df.empty:
        st.info("No snapshots yet — is poll_loop.py running?")
    else:
        def _row_style(row):
            color = "#d4edda" if row["sum_best_ask"] < 1.0 else ""
            return [f"background-color: {color}"] * len(row)

        display = snap_df[["question", "ts", "sum_best_ask", "implied_edge", "n_conditions"]]
        styled_live = (
            display.style.format(
                {
                    "sum_best_ask": "{:.4f}",
                    "implied_edge": "{:.4f}",
                }
            )
            .apply(_row_style, axis=1)
        )
        st.dataframe(styled_live, use_container_width=True)

        # Market detail drill-down
        st.divider()
        st.subheader("Market history")
        market_options = snap_df[["question", "market_id"]].drop_duplicates()
        selected_q = st.selectbox(
            "Select a market",
            options=market_options["question"].tolist(),
        )
        if selected_q:
            sel_id = market_options.loc[
                market_options["question"] == selected_q, "market_id"
            ].iloc[0]
            hist_df = _market_history(db_path, sel_id)
            if not hist_df.empty:
                fig3 = px.scatter(
                    hist_df,
                    x="ts",
                    y="sum_best_ask",
                    labels={"ts": "Time", "sum_best_ask": "Σ best ask"},
                    template="simple_white",
                    title=selected_q,
                )
                fig3.add_hline(y=1.0, line_dash="dash", line_color="red")
                st.plotly_chart(fig3, use_container_width=True)

    if auto_refresh:
        time.sleep(5)
        st.rerun()
